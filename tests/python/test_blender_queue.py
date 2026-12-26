"""Simulate queue retries and worker disappearance without credentials or network access."""

import io
import ssl
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

import requests
from PIL import Image

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "tools"), str(ROOT / "lib/blender")]

from blender_salad_queue import CatalogError, SaladQueueProbe
from blender_queue import QueueTransfers
from blender_session import digest
from blender_state import Journal, StaleLease
from blender_storage import Outputs, PrivateStore
from frame_upload import upload
from test_blender_job import RenderJob, fixture


class QueueTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        args = fixture()
        args["settings"]["depth"] = 8
        args["checks"]["resolution"] = [64, 32]
        args["execution"].update(batch_size=1, max_retries=1, lease_seconds=30)
        self.job = RenderJob.resolve(**args, frames=[1, 2001])
        self.now = 100
        self.client = Mock()
        self.client.generate_presigned_url.return_value = (
            "https://bucket.invalid/object?private"
        )
        self.restart()
        self.lease = self.db.claim(self.key, "one")[0]
        self.image = self.root / "source.png"
        Image.new("RGBA", (64, 32), "blue").save(self.image)
        self.data = self.image.read_bytes()
        self.sha = digest(self.image)
        self.url = self.queue.issue(self.lease, self.sha, len(self.data))

    def restart(self):
        self.db = Journal(self.root / "state", clock=lambda: self.now)
        self.addCleanup(self.db.close)
        self.key = self.db.submit(self.job)
        self.outputs = Outputs(self.root, self.job)
        store = PrivateStore(
            self.client, "bucket", self.job, journal=self.db, clock=lambda: self.now
        )
        self.queue = QueueTransfers(store, self.outputs)

    def test_lost_reply_and_recovery(self):
        args = self.client.generate_presigned_url.call_args.kwargs
        self.assertEqual(args["Params"]["IfNoneMatch"], "*")
        self.assertEqual(args["Params"]["ContentLength"], len(self.data))
        self.assertEqual(args["ExpiresIn"], 30)
        conn = Mock()
        conn.getresponse.side_effect = [ConnectionResetError(), Mock(status=412)]
        result = upload(
            self.url,
            self.data,
            20,
            clock=lambda: 0,
            connect=Mock(return_value=conn),
            sleep=Mock(),
        )
        self.assertEqual(result, {"attempts": 2, "already_present": True})
        self.assertEqual(conn.request.call_args_list[0], conn.request.call_args_list[1])
        self.assertEqual(
            conn.request.call_args.kwargs["headers"], {"If-None-Match": "*"}
        )
        self.client.get_object.side_effect = [
            OSError("private"),
            {"Body": io.BytesIO(b"partial")},
            {"Body": io.BytesIO(self.data)},
        ]
        self.assertEqual(self.queue.collect(self.lease), "pending")
        self.assertEqual(self.queue.collect(self.lease), "pending")
        self.assertEqual(self.db.status(self.key)["outstanding"], 2)
        self.db.close()
        self.restart()
        self.client.delete_object.side_effect = [OSError("lost response"), None]
        self.assertEqual(self.queue.recover()["cleanup_failed"], 1)
        self.assertEqual(self.db.status(self.key)["counts"]["COMPLETED"], 1)
        self.db.close()
        self.restart()
        self.assertEqual(self.queue.recover()["accepted"], 1)
        self.assertEqual(self.queue.collect(self.lease), "accepted")
        self.assertEqual(self.client.get_object.call_count, 3)
        self.assertEqual(self.db.claim(self.key, "two")[0].frame, 2001)
        self.assertEqual(digest(self.outputs.blobs / self.sha), self.sha)

    def test_redelivery_limit_expiry_and_cancel(self):
        with self.assertRaises(ValueError):
            self.queue.issue(self.lease, "b" * 64, len(self.data))
        for _ in range(3):
            self.queue.issue(self.lease, self.sha, len(self.data))
        self.db.close()
        self.restart()
        with self.assertRaises(ValueError):
            self.queue.issue(self.lease, self.sha, len(self.data))
        self.now += 31
        retry = self.db.claim(self.key, "two")[0]
        self.assertEqual(retry.frame, self.lease.frame)
        self.assertNotEqual(retry.token, self.lease.token)
        self.assertEqual(self.queue.collect(self.lease), "discarded")
        with self.assertRaises(StaleLease):
            self.queue.issue(self.lease, self.sha, len(self.data))
        self.queue.issue(retry, self.sha, len(self.data))
        self.db.cancel(self.key)
        self.assertEqual(self.queue.recover()["discarded"], 1)
        self.assertEqual(self.client.delete_object.call_count, 2)
        self.client.get_object.assert_not_called()

    def test_interruption_preserves_frames(self):
        self.client.get_object.return_value = {"Body": io.BytesIO(self.data)}
        self.assertEqual(self.queue.collect(self.lease), "accepted")
        lost = self.db.claim(self.key, "one")[0]
        self.queue.issue(lost, self.sha, len(self.data))
        self.client.get_object.side_effect = [
            OSError(),
            {"Body": io.BytesIO(self.data)},
        ]
        self.assertEqual(self.queue.collect(lost), "pending")
        self.db.close()
        self.now += 31
        self.restart()
        self.assertEqual(self.queue.recover()["discarded"], 1)
        retry = self.db.claim(self.key, "two")[0]
        self.assertEqual(retry.frame, 2001)
        self.queue.issue(retry, self.sha, len(self.data))
        self.assertEqual(self.queue.collect(retry), "accepted")
        self.assertEqual(self.db.claim(self.key, "two"), [])
        self.db.complete(self.key)
        self.assertEqual(self.db.status(self.key)["retries"], 1)
        self.assertEqual(len(self.outputs.sequence(self.db, self.root / "frames")), 2)

    def test_bad_image_consumes_retry_and_never_completes(self):
        import hashlib

        self.now += 31
        retry = self.db.claim(self.key, "two")[0]
        bad = b"broken"
        self.queue.issue(retry, hashlib.sha256(bad).hexdigest(), len(bad))
        self.client.get_object.return_value = {"Body": io.BytesIO(bad)}
        self.assertEqual(self.queue.collect(retry), "discarded")
        self.assertEqual(self.db.status(self.key)["counts"]["FAILED"], 1)
        self.assertEqual(self.db.claim(self.key, "three")[0].frame, 2001)

    def test_distinguish_local_disk_failure_from_cleanup(self):
        from unittest.mock import patch

        self.client.get_object.return_value = {"Body": io.BytesIO(self.data)}
        with patch.object(self.outputs, "publish", side_effect=OSError("disk full")):
            counts = self.queue.recover()
        self.assertEqual((counts["io_failed"], counts["cleanup_failed"]), (1, 0))
        self.client.delete_object.assert_not_called()
        with patch.object(self.queue.store, "fetch", side_effect=StaleLease()):
            self.assertEqual(self.queue.recover()["discarded"], 1)

    def test_expiry_during_validation(self):
        from unittest.mock import patch

        def invalid(*args):
            self.now += 31
            raise ValueError("Invalid image")

        self.client.get_object.return_value = {"Body": io.BytesIO(self.data)}
        with patch.object(self.outputs, "publish", invalid):
            self.assertEqual(self.queue.recover()["discarded"], 1)
        self.assertEqual(self.db.claim(self.key, "two")[0].frame, 1)

    def test_conflict_retry_and_deadline(self):
        conn = Mock()
        conn.getresponse.side_effect = [Mock(status=409), Mock(status=200)]
        kwargs = {"connect": Mock(return_value=conn), "sleep": Mock()}
        result = upload(self.url, self.data, 20, clock=lambda: 0, **kwargs)
        self.assertEqual(result["attempts"], 2)
        conn.reset_mock()
        with self.assertRaises(OSError):
            upload(self.url, self.data, 20, clock=Mock(side_effect=[0, 21]), **kwargs)
        conn.getresponse.assert_not_called()

    def test_worker_stops(self):
        for error, count in [
            (ssl.SSLCertVerificationError(), 1),
            (OSError("private"), 3),
            (None, 1),
        ]:
            conn = Mock()
            conn.getresponse.side_effect = error
            conn.getresponse.return_value.status = 403
            with self.assertRaisesRegex(OSError, "^Frame upload failed$"):
                upload(
                    self.url,
                    self.data,
                    20,
                    clock=lambda: 0,
                    connect=Mock(return_value=conn),
                    sleep=Mock(),
                )
            self.assertEqual(conn.request.call_count, count)
        connect = Mock()
        with self.assertRaises(OSError):
            upload(self.url, self.data, 10, clock=lambda: 10, connect=connect)
        connect.assert_not_called()

    def test_recovery_skips_live_peer(self):
        self.db.db.execute(
            """INSERT INTO workers(id,job,state,started,deadline,seen,reserved)
            VALUES('one',?,'BUSY',100,200,100,1)""", (self.key,)
        )
        self.client.get_object.return_value = {"Body": io.BytesIO(self.data)}
        self.restart()
        self.assertFalse(any(self.queue.recover().values()))
        self.client.get_object.assert_not_called()
        self.client.delete_object.assert_not_called()
        self.db.db.execute("UPDATE workers SET state='CLOSED' WHERE id='one'")
        self.assertEqual(self.queue.recover()["accepted"], 1)
        self.assertEqual(self.db.status(self.key)["outstanding"], 1)

    def test_worker_deadline_and_expiry_while_signing(self):
        with self.assertRaises(StaleLease):
            self.queue.issue(self.lease, self.sha, len(self.data), deadline=self.now)
        self.queue.issue(self.lease, self.sha, len(self.data), deadline=self.now + 3)
        self.assertEqual(self.client.generate_presigned_url.call_args.kwargs["ExpiresIn"], 3)

        def delayed(*args, **kwargs):
            self.now += 3
            return self.url

        self.client.generate_presigned_url.side_effect = delayed
        with self.assertRaises(StaleLease):
            self.queue.issue(self.lease, self.sha, len(self.data), deadline=self.now + 3)


def attached_group():
    return dict(id="98a165d5-2155-498a-bc6d-231ac12729b9", replicas=1,
                queue_connection=dict(queue_name="probe", port=8080, path="/render"))


class HostedProbeTests(unittest.TestCase):
    queue_id = "803ef488-0594-41da-8dcb-82bf7388f32b"
    receipt = "e438db8b-c23c-4653-b0bb-99f9eae0466b"

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name) / "probe.db"
        self.group = {"name": "probe", "id": self.queue_id, "container_groups": [attached_group()]}
        self.job = {"id": self.receipt, "status": "running"}
        self.session = Mock()
        self.session.request.side_effect = self.respond
        self.open_probe()

    def open_probe(self):
        self.db = Journal(self.path)
        self.addCleanup(self.db.close)
        self.probe = SaladQueueProbe(self.session, ("private", "org", "project"), self.db,
                                     "probe", self.queue_id)

    def respond(self, method, url, **kwargs):
        self.assertFalse(kwargs["allow_redirects"])
        self.assertEqual(kwargs["headers"], {"Salad-Api-Key": "private"})
        base = "https://api.salad.com/api/public/organizations/org/projects/project/queues/probe"
        response = Mock(status_code=200)
        if url == base:
            self.assertEqual(method, "GET")
            response.json.return_value = self.group
        elif method == "POST":
            self.assertEqual(url, base + "/jobs")
            body = kwargs["json"]
            self.assertEqual(list(body), ["input"])
            self.assertEqual(list(body["input"]), ["toolkit_probe"])
            self.job.update(body)
            response.json.return_value = self.job
        else:
            self.assertEqual(url, base + "/jobs/" + self.receipt)
            self.assertIn(method, ("DELETE", "GET"))
            response.json.return_value = self.job
        return response

    def methods(self):
        return [call.args[0] for call in self.session.request.call_args_list]

    def test_missing_or_unexpected_consumer_never_posts(self):
        group = attached_group()
        for groups in (None, [], [None], [group, group], [dict(group, id=self.receipt)],
                       [dict(group, replicas=True)], [dict(group, replicas=2)],
                       [dict(group, queue_connection=None)],
                       [dict(group, queue_connection=dict(group["queue_connection"], path="/other"))]):
            with self.subTest(groups=groups), patch.dict(self.group, container_groups=groups):
                with self.assertRaises(CatalogError):
                    self.probe.submit_once(group_id=group["id"])
        self.assertNotIn("POST", self.methods())
        self.assertEqual(self.db.db.execute("SELECT COUNT(*) FROM salad_probes").fetchone()[0], 0)
        self.probe.submit_once(group_id=group["id"])
        self.group["container_groups"] = []
        self.assertEqual(self.probe.cancel(), "running")
        self.assertEqual(self.methods().count("DELETE"), 1)

    def test_restart_and_delayed_cancel(self):
        self.probe.submit_once(group_id=attached_group()["id"])
        self.db.close()
        self.open_probe()
        with self.assertRaises(CatalogError):
            self.probe.submit_once(group_id=attached_group()["id"])
        self.assertEqual(self.probe.cancel(), "running")
        self.job["status"] = "cancelled"
        self.assertEqual(self.probe.cancel(), "cancelled")
        self.assertEqual(self.methods().count("DELETE"), 1)
        self.assertEqual(self.methods().count("POST"), 1)

    def test_lost_create_reply_never_reposted(self):
        self.session.request.side_effect = [self.respond("GET", self.probe.base,
            headers=self.probe.headers, allow_redirects=False), requests.Timeout("private")]
        with self.assertRaises(CatalogError) as error:
            self.probe.submit_once(group_id=attached_group()["id"])
        self.assertNotIn("private", str(error.exception))
        self.session.request.side_effect = self.respond
        self.open_probe()
        with self.assertRaises(CatalogError):
            self.probe.submit_once(group_id=attached_group()["id"])
        with self.assertRaises(CatalogError):
            self.probe.cancel()
        self.assertEqual(self.methods(), ["GET", "POST", "GET"])

    def test_mismatched_queue_job_and_marker(self):
        self.probe.submit_once(group_id=attached_group()["id"])
        for data, key, value in ((self.group, "id", self.receipt), (self.job, "id", self.queue_id),
                                 (self.job, "input", {}), (self.job, "status", "private")):
            with self.subTest(key=key), patch.dict(data, {key: value}), self.assertRaises(CatalogError):
                self.probe.cancel()
        self.assertNotIn("DELETE", self.methods())

    def test_success_is_only_an_observation(self):
        self.probe.submit_once(group_id=attached_group()["id"])
        self.job.update(status="succeeded", output={"private": "untrusted"})
        self.assertEqual(self.probe.observe(), "succeeded")
        self.assertEqual(self.db.db.execute("SELECT COUNT(*) FROM frames").fetchone()[0], 0)

    def test_scope_and_invalid_receipt(self):
        with self.assertRaises(CatalogError):
            SaladQueueProbe(self.session, ("key", "org", "project"), self.db, "../other", self.queue_id)
        self.session.request.assert_not_called()
        self.job["id"] = "../other"
        with self.assertRaises(CatalogError):
            self.probe.submit_once(group_id=attached_group()["id"])
        with self.assertRaises(CatalogError):
            self.probe.submit_once(group_id=attached_group()["id"])
        self.assertEqual(self.methods().count("POST"), 1)

    def test_changed_project_and_redirect(self):
        self.probe.submit_once(group_id=attached_group()["id"])
        other = SaladQueueProbe(self.session, ("private", "org", "other"), self.db,
                                "probe", self.queue_id)
        with self.assertRaises(CatalogError):
            other.cancel()
        self.assertEqual(self.methods(), ["GET", "POST"])
        self.session.request.side_effect = [Mock(status_code=302)]
        with self.assertRaises(CatalogError):
            self.probe.cancel()
        self.assertEqual(self.methods(), ["GET", "POST", "GET"])


class LocalDeliveryTests(unittest.TestCase):
    def setUp(self):
        import threading
        from salad_delivery import DeliveryServer

        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        db = Journal(Path(tmp.name) / "probe.db")
        self.addCleanup(db.close)
        session = Mock()
        probe = SaladQueueProbe(session, ("private", "org", "project"), db, "probe", HostedProbeTests.queue_id)
        self.now = 10
        self.server = DeliveryServer(probe.delivery_digest(), 30, port=0, clock=lambda: self.now)
        self.addCleanup(self.server.server_close)
        thread = threading.Thread(target=self.server.serve_forever, kwargs={"poll_interval": 0.01}, daemon=True)
        thread.start()
        self.addCleanup(thread.join, 2)
        self.addCleanup(self.server.shutdown)

        def respond(method, url, **kwargs):
            result = Mock(status_code=200)
            if method == "GET":
                result.json.return_value = {"id": probe.queue_id, "name": probe.name, "container_groups": [attached_group()]}
            else:
                self.payload = kwargs["json"]["input"]
                result.json.return_value = {"id": HostedProbeTests.receipt, "input": self.payload}
            return result

        session.request.side_effect = respond
        probe.submit_once(group_id=attached_group()["id"])
        self.db = db

    def send(self, body=None, path="/render", method="POST", job=HostedProbeTests.receipt):
        import http.client
        import json

        if body is None:
            body = json.dumps(self.payload)
        conn = http.client.HTTPConnection(*self.server.server_address, timeout=5)
        try:
            headers = {"Content-Type": "application/json"}
            if job:
                headers["Salad-Job-Id"] = job
            conn.request(method, path, body=body, headers=headers)
            response = conn.getresponse()
            self.assertEqual(json.loads(response.read()), {"ok": response.status == 200})
            return response.status
        finally:
            conn.close()

    @patch("market_worker.run")
    def test_delivery_is_bound_and_success_is_cached(self, render):
        self.assertEqual(self.send("", "/ready", "GET"), 200)
        for body in ('{"toolkit_probe":"wrong"}', '{"toolkit_probe":"x","toolkit_probe":"y"}',
                     '{"toolkit_probe":"x","request":{}}', "x" * 1000, "null", "[]"):
            self.assertEqual(self.send(body), 503)
        self.assertEqual(self.send(path="/other"), 503)
        self.assertEqual(self.send(job=None), 503)
        self.assertEqual(self.send(job="invalid"), 503)
        render.assert_not_called()
        for _ in range(4):
            self.assertEqual(self.send(), 200)
        self.assertEqual(self.send(job=HostedProbeTests.queue_id), 503)
        render.assert_called_once_with(single_deadline=40)
        self.assertEqual(self.db.db.execute("SELECT COUNT(*) FROM frames").fetchone()[0], 0)
        self.now = 40
        self.assertEqual(self.send(), 503)
        self.assertEqual(self.send("", "/ready", "GET"), 503)

    @patch("market_worker.run", side_effect=TimeoutError("private"))
    def test_ambiguous_upload_never_restarts_blender(self, render):
        for _ in range(4):
            self.assertEqual(self.send(), 500)
        render.assert_called_once()

    @patch("market_worker.run")
    def test_expired_delivery_cannot_acknowledge(self, render):
        render.side_effect = lambda **kwargs: setattr(self, "now", 41)
        self.assertEqual(self.send(), 500)
        self.assertEqual(self.send(), 503)
        render.assert_called_once()

    @patch("market_worker.run")
    def test_lost_http_response_replays_ack_without_another_upload(self, render):
        import http.client
        from salad_delivery import _Handler

        with patch.object(_Handler, "_reply", side_effect=BrokenPipeError()):
            with self.assertRaises(http.client.RemoteDisconnected):
                self.send()
        self.assertEqual(self.send(), 200)
        render.assert_called_once()

    def test_delivery_entrypoint_exits_at_deadline(self):
        import os
        import salad_delivery

        real_server = salad_delivery.DeliveryServer

        def create(expected, seconds):
            self.assertEqual(expected, "a" * 64)
            self.assertEqual(seconds, 10)
            return real_server(expected, seconds, port=0, clock=Mock(side_effect=[0, 10]))

        with patch.dict(os.environ, {"CR_SECONDS": "10", "CR_DELIVERY_SHA": "a" * 64}), patch.object(
            salad_delivery, "DeliveryServer", side_effect=create
        ) as constructor:
            salad_delivery.run()
        constructor.assert_called_once()


class SdkDiagnosticsTests(unittest.TestCase):
    def test_only_fixed_stages_leave_the_pipe(self):
        from salad_sdk import stages

        stamp = b"2026/12/18 15:29:09 "
        lines = [
            b"INFO starting SaladCloud Job Queue worker... version=private",
            b"INFO token expired token=private",
            b"INFO readiness changed ready=true",
            b"ERROR failed to open job stream error=private",
            b"ERROR failed to open job stream error=another",
            b"INFO received job job=private",
            b"INFO job completed jobId=private",
            b"INFO stopped SaladCloud Job Queue worker",
        ]
        stream = io.BytesIO(b"".join(stamp + line + b"\n" for line in lines))
        self.assertEqual(list(stages(stream)), [
            "started", "ready", "stream_failed", "received", "completed", "stopped",
        ])

    def test_overlong_continuations_are_never_events(self):
        from salad_sdk import stages

        stamp = b"2026/12/18 15:29:09 "
        raw = b"x" * 4096 + stamp + b"INFO received job job=private\n"
        raw += stamp + b"ERROR failed to fetch workload instance status error=" + b"\xff" * 20000
        self.assertEqual(list(stages(io.BytesIO(raw))), ["status_failed"])
