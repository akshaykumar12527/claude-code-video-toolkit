"""Offline studio tests. Never call a cloud provider."""

import argparse
import json
from pathlib import Path
import signal
import subprocess
import sys
import tempfile
import time
import threading
import unittest
from unittest.mock import patch, Mock

from PIL import Image, ImageChops

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))
import blender_session as studio
import blender_pod as pod
import blender_experiment as experiment


class StudioTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name)

    def test_bad_inputs(self):
        for text in ("0-1000", "2-1", "1.5", "foo", "-1"):
            with self.assertRaises(ValueError):
                studio.frames(text)
        for val in (True, float("nan"), -1, "code"):
            with self.assertRaises(ValueError):
                studio.validate({"lamp.energy": val})
        with self.assertRaises(ValueError):
            studio.session_dir("../private")
        self.assertEqual(list(studio.frames("1-3")), [1, 2, 3])
        self.assertEqual(experiment.summary([9, 1, 2]), dict(count=3, median_s=2, p95_s=9))

    def test_manifest(self):
        scene = self.folder / "test.blend"
        scene.write_bytes(b"scene")
        tex = self.folder / "tex.png"
        with self.assertRaisesRegex(ValueError, "Missing"):
            studio.assets(scene, ["//tex.png"])
        tex.write_bytes(b"texture")
        first = studio.assets(scene, ["//tex.png"], True)
        tex.write_bytes(b"change")
        self.assertNotEqual(first, studio.assets(scene, ["//tex.png"], True))
        (self.folder / "fire.mp4").write_bytes(b"movie")
        self.assertIn("fire.mp4", studio.assets(scene, ["//fire.mp4"], True))
        (self.folder / ".env").touch()
        for ref in ("//.env", str(tex), "//../" + self.folder.name + "/tex.png"):
            with self.assertRaises(ValueError):
                studio.assets(scene, [ref], True)

    def test_a_remote_session_refuses_image_sequences(self):
        class Fake:
            def __init__(self, *_):
                pass

            def start(self):
                return dict(dependencies=[], sequences=["snow.0001.png"], frames=[1, 9])

            def close(self):
                pass

        scene = self.folder / "s.blend"
        scene.touch()
        args = argparse.Namespace(scene=scene, cloud="runpod", max_seconds=5, idle_timeout=3)
        with patch.object(studio, "Worker", Fake), self.assertRaisesRegex(ValueError, "snow.0001.png"):
            studio.serve(args, self.folder)

    def test_checkpoints_are_isolated_and_immutable(self):
        studio.checkpoint(self.folder, "rev", "v1", {})
        other = self.folder / "other"
        other.mkdir()
        with self.assertRaises(FileNotFoundError):
            studio.checkpoint(other, "rev", "v1")
        for rev, name, edits in (("x", "v1", None), ("rev", "v1", {}), ("rev", "../path", {})):
            with self.assertRaises(ValueError):
                studio.checkpoint(self.folder, rev, name, edits)

    def test_orphan(self):
        studio.write(self.folder / "status.json", {"status": "ready"})
        self.assertEqual(studio.status_of(self.folder)["status"], "orphaned")
        with studio.lock(self.folder / "server.lock"):
            self.assertEqual(studio.status_of(self.folder)["status"], "ready")

    def test_windows_lock_releases_after_error(self):
        crt = Mock(LK_NBLCK=2, LK_UNLCK=0)
        path = self.folder / "journal.lock"
        with patch.dict(sys.modules, {"msvcrt": crt}), patch.object(studio.os, "name", "nt"):
            with self.assertRaisesRegex(ValueError, "interrupted"):
                with studio.lock(path):
                    raise ValueError("interrupted")
            self.assertEqual([c.args[1:] for c in crt.locking.call_args_list], [(2, 1), (0, 1)])
            crt.locking.side_effect = PermissionError(13, "busy")
            with self.assertRaisesRegex(RuntimeError, "Already busy"):
                with studio.lock(path):
                    self.fail("Lock contention must stop the writer")

    def test_idle_deadline_and_render_cleanup(self):
        class Fake(studio.Worker):
            def start(self):
                self.info = {"dependencies": [], "frames": [1, 10]}
                self.proc = Mock()
                self.proc.poll.return_value = None
                return self.info

            def close(self):
                self.folder.joinpath("closed").touch()

        scene = self.folder / "empty.blend"
        scene.touch()
        args = argparse.Namespace(scene=scene, cloud="local", max_seconds=5, idle_timeout=0.05)
        with patch.object(studio, "Worker", Fake):
            studio.serve(args, self.folder)
        self.assertEqual(studio.status_of(self.folder)["status"], "closed")
        self.assertTrue((self.folder / "closed").exists())

    def test_provision_status_survives_controller_shutdown(self):
        scene = self.folder / "empty.blend"
        scene.touch()
        args = argparse.Namespace(scene=scene, cloud="runpod", max_seconds=60, idle_timeout=10)
        detail = dict(stage="waiting_for_direct_port", elapsed_s=5, limit_s=5, timed_out=True)

        def timeout(*args, progress):
            progress(detail)
            self.assertEqual(studio.read(self.folder / "status.json")["provision"], detail)
            raise TimeoutError("startup")

        with (
            patch.object(studio.Worker, "start", return_value=dict(blender="5", dependencies=[])),
            patch.object(pod, "lease", timeout),
            self.assertRaisesRegex(TimeoutError, "startup"),
        ):
            studio.serve(args, self.folder)
        status = studio.status_of(self.folder)
        self.assertEqual(status["status"], "closed")
        self.assertEqual(status["provision"], detail)

    def test_restore_restarts_only_after_checkpoint_validation(self):
        class Fake(studio.Worker):
            counter = 0

            def start(self):
                self.counter += 1
                self.info = dict(
                    pid=self.counter,
                    blender="5",
                    build="abc",
                    device="CPU",
                    startup_s=0.1,
                    dependencies=[],
                    frames=[1, 10],
                )
                self.proc = Mock()
                self.proc.poll.return_value = None
                return self.info

            def close(self):
                pass

        scene = self.folder / "empty.blend"
        scene.touch()
        revision = studio.scene_revision(studio.assets(scene, []))
        studio.checkpoint(self.folder, revision, "camera", {"camera.lens": 55})
        studio.checkpoint(self.folder, "stale", "old", {})
        args = argparse.Namespace(scene=scene, cloud="local", max_seconds=5, idle_timeout=3)
        with patch.object(studio, "Worker", Fake):
            server = threading.Thread(target=studio.serve, args=(args, self.folder))
            server.start()
            try:
                for _ in range(100):
                    path = self.folder / "status.json"
                    if path.exists() and studio.read(path)["status"] == "ready":
                        break
                    time.sleep(0.01)
                with self.assertRaisesRegex(RuntimeError, "changed"):
                    studio.call(self.folder, "restore", name="old", restart=True)
                self.assertEqual(studio.status_of(self.folder)["worker"]["pid"], 1)
                result = studio.call(self.folder, "restore", name="camera", restart=True)
                self.assertEqual(result["pid"], 2)
                self.assertEqual(result["edits"], {"camera.lens": 55})
                self.assertEqual(studio.status_of(self.folder)["worker"]["pid"], 2)
            finally:
                (self.folder / "cancel").touch()
                server.join(6)
            self.assertFalse(server.is_alive())

    def test_idle_recovery_rejects_changed_device(self):
        class Fake(studio.Worker):
            def start(self):
                device = "CPU" if self.proc is None else "GPU"
                self.info = dict(blender="5", build="abc", device=device, dependencies=[])
                self.proc = Mock()
                self.proc.poll.return_value = 1
                return self.info

            def close(self):
                pass

        scene = self.folder / "empty.blend"
        scene.touch()
        args = argparse.Namespace(scene=scene, cloud="local", max_seconds=5, idle_timeout=1)
        with patch.object(studio, "Worker", Fake), self.assertRaisesRegex(InterruptedError, "changed"):
            studio.serve(args, self.folder)
        self.assertEqual(studio.status_of(self.folder)["status"], "closed")

    def test_retry_rejects_changed_worker(self):
        worker = studio.Worker(studio.Local(), None, self.folder, time.monotonic() + 10)
        worker.info = dict(blender="5", build="abc", device="CPU")
        worker.proc = Mock()
        worker.proc.stdin.write.side_effect = BrokenPipeError()
        for field in ("blender", "build", "device"):
            changed = {**worker.info, field: "different"}
            with self.subTest(field=field), patch.object(worker, "start", return_value=changed):
                with self.assertRaisesRegex(InterruptedError, "changed on restart"):
                    worker.render({})

    def test_runpod_sync_reuses_blobs(self):
        scene = self.folder / "test.blend"
        scene.write_bytes(b"scene")
        provider = pod.Pod("pods/p", self.folder, studio.assets(scene, []), time.monotonic() + 30, 1)
        with patch.object(pod, "api", return_value={"exitCode": 0, "stdout": "ssh-ed25519 YWJj"}):
            provider.connect(dict(host="192.0.2.1", port=22))
        uploads = []

        def sync(command, source=None):
            if source:
                uploads.append(source.name)
            return int("sha256sum" in command and not source and len(uploads) < 2)

        with patch.object(provider, "run", sync):
            for _ in range(2):
                cmd = provider.command(scene)
                self.assertIn("StrictHostKeyChecking=yes", cmd)
                self.assertIn("./test.blend", cmd[-1])
                self.assertTrue(cmd[-1].endswith("optix"))
        self.assertEqual(len(uploads), 2)

    @unittest.skipUnless(studio.blender_render.installed_blender(), "Blender required")
    def test_real_render_and_restart(self):
        scene = self.folder / "test.blend"
        subprocess.run(
            [
                studio.blender_render.find_blender(),
                "-b",
                "--factory-startup",
                "--python-exit-code",
                "1",
                "--python-expr",
                f"import bpy; bpy.ops.wm.save_as_mainfile(filepath={str(scene)!r})",
            ],
            check=True,
            stdout=subprocess.DEVNULL,
        )
        worker = studio.Worker(studio.Local(), scene, self.folder, time.monotonic() + 80)
        self.addCleanup(worker.close)
        worker.start()
        job = dict(mode="inspect", frame=1, edits={}, seed=5)
        first = worker.render(job)
        with self.assertRaises(ValueError):
            worker.render(dict(job, edits={"Cube.x": 3, "Cube.python": 1}))
        moved = worker.render(dict(job, edits={"Cube.x": 3}))
        restored = worker.render(job)

        def rgb(data):
            return Image.open(data["path"]).convert("RGB")

        self.assertEqual(rgb(first).size, (640, 360))
        self.assertEqual(first["pid"], moved["pid"])
        self.assertIsNotNone(ImageChops.difference(rgb(first), rgb(moved)).getbbox())
        self.assertIsNone(ImageChops.difference(rgb(first), rgb(restored)).getbbox())
        worker.proc.kill()
        worker.proc.wait()
        new = worker.render(dict(job, mode="draft"))
        self.assertNotEqual(first["pid"], new["pid"])
        self.assertEqual(rgb(new).size, (960, 540))
        (self.folder / "cancel").touch()
        with self.assertRaises(InterruptedError):
            worker.render(job)


class LeaseTests(unittest.TestCase):
    def setUp(self):
        self.args = argparse.Namespace(
            op="start",
            gpu="4090",
            temporary_key=False,
            authorize_spend=True,
            budget_usd=1,
            project_budget_usd=1,
            max_hourly_usd=1,
            max_seconds=600,
            image="test@sha256:" + "a" * 64,
        )
        self.plan = dict(stock="HIGH", gpu_usd_h=0.8, model="NVIDIA GeForce RTX 4090")

    def test_invalid_provision_limit_stops_before_blender(self):
        for value in ("0", "-1", "1.5"):
            argv = ["studio", "start", "test.blend", "--cloud", "runpod", "--provision-timeout", value]
            with (
                self.subTest(value=value),
                patch.object(sys, "argv", argv),
                patch.object(sys, "stderr"),
                patch.object(studio, "serve") as serve,
                self.assertRaises(SystemExit) as result,
            ):
                studio.main()
            self.assertEqual(result.exception.code, 2)
            serve.assert_not_called()

    def test_invalid_provision_limit_never_reserves(self):
        with patch.object(pod, "api") as api:
            for value in (0, -1):
                self.args.provision_timeout = value
                with self.assertRaisesRegex(ValueError, "provision-timeout"):
                    with pod.lease(self.args, Path("."), {}, time.monotonic() + 600):
                        self.fail()
            api.assert_not_called()

    def test_provision_deadline_and_receipts(self):
        # A fake clock lets us test slow boots without paying for a Pod or sleeping.
        for scenario in ("default", "extended", "short", "key", "late", "cancel"):
            with self.subTest(scenario=scenario), tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp)
                folder = root / "session"
                folder.mkdir()
                now = 0
                calls, events = [], []
                if scenario != "default":
                    self.args.provision_timeout = 360 if scenario in ("extended", "short") else 5
                deadline = 60 if scenario == "short" else 600

                def sleep(seconds):
                    nonlocal now
                    now += seconds
                    if scenario == "cancel":
                        (folder / "cancel").touch()

                def fake(method, path, body=None):
                    calls.append(method)
                    if method == "POST":
                        fake.timer = body["stopAt"]
                        return {"id": "test"}
                    if method == "PATCH":
                        self.assertEqual(body["stopAt"], fake.timer)
                    if method == "GET":
                        direct = {}
                        if now >= 246 or scenario in ("key", "late"):
                            direct = dict(host="192.0.2.1", port=22)
                        return dict(stopAt=fake.timer, cost=0.8, gpu=dict(id=self.plan["model"], count=1),
                                    ssh=dict(direct=direct))

                def connect(direct):
                    if scenario == "key":
                        raise pod.HostNotReady()
                    if scenario == "late":
                        sleep(6)

                with (
                    patch.object(pod, "pods", return_value=[]),
                    patch.object(pod, "inspect_cloud", return_value=self.plan),
                    patch.object(pod, "api", fake),
                    patch.object(pod.time, "monotonic", lambda: now),
                    patch.object(pod.time, "sleep", sleep),
                    patch.object(pod.Pod, "connect", side_effect=connect),
                ):
                    lease = pod.lease(self.args, folder, {}, deadline, progress=events.append)
                    if scenario == "extended":
                        with lease as provider:
                            self.assertEqual(provider.provision_s, 246)
                            self.assertEqual(provider.deadline, deadline)
                        self.assertEqual(events[-1]["stage"], "connected")
                    elif scenario == "cancel":
                        with self.assertRaises(InterruptedError), lease:
                            self.fail()
                    else:
                        reason = "session deadline" if scenario == "short" else "--provision-timeout"
                        with self.assertRaisesRegex(TimeoutError, reason), lease:
                            self.fail()
                        self.assertTrue(events[-1]["timed_out"])
                        expected = "waiting_for_host_key" if scenario in ("key", "late") else "waiting_for_direct_port"
                        self.assertEqual(events[-1]["stage"], expected)
                        self.assertEqual(now, dict(default=240, short=60, key=5, late=6)[scenario])
                self.assertEqual(calls.count("POST"), 1)
                self.assertEqual(calls[-1], "DELETE")
                entry, = studio.read(root / "pod-receipts.json")
                self.assertEqual(entry["status"], "terminated")
                self.assertEqual(entry["provision"], events[-1])
                self.assertNotIn("192.0.2.1", json.dumps(events))

    def test_charge_requires_posted_records(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            ledger = root / "pod-receipts.json"
            entry = dict(id="one", status="terminated", started=1, elapsed_s=600, reserved_usd=0.25)
            studio.write(ledger, [entry])
            meta = dict(
                query=dict(podId="one"), totals=dict(totalAmount=0), uniquePodCount=0, recordCount=0
            )
            page = dict(metadata=meta, records=[])
            with patch.object(pod, "api", return_value=page) as api:
                self.assertIsNone(pod.reconcile(root)[0]["billed_usd"])
                self.assertEqual(studio.read(ledger), [entry])
                api.assert_called_with(
                    "GET",
                    "billing/pods?podId=one&startTime=1970-01-01T00:00:00Z&endTime=1970-01-02T00:00:00Z",
                )
                page["records"].append({"timeBilledMs": 300123})
                meta.update(uniquePodCount=1, recordCount=1, totals=dict(totalAmount=0.12))
                self.assertEqual(pod.reconcile(root)[0]["billed_usd"], 0.12)
                self.assertEqual(studio.read(ledger)[0]["billed_s"], 300.123)
                page["records"][0]["timeBilledMs"] = 599500
                meta["totals"]["totalAmount"] = 0.21
                refreshed = pod.reconcile(root)[0]
                self.assertEqual(refreshed["billed_s"], 599.5)
                self.assertEqual(refreshed["elapsed_s"], 600)
                self.assertEqual(studio.read(ledger)[0]["billed_usd"], 0.21)
                self.assertEqual(studio.read(ledger)[0]["reserved_usd"], 0.25)
                meta["query"]["podId"] = "other"
                with self.assertRaises(RuntimeError):
                    pod.reconcile(root)

    def test_recovered_receipt_without_controller_time(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            ledger = root / "pod-receipts.json"
            entry = dict(status="terminated", started=1, reserved_usd=0.25)
            studio.write(ledger, [entry])
            with patch.object(pod, "api") as api, patch.object(pod.time, "time", return_value=172801):
                with self.assertRaisesRegex(RuntimeError, "cleanup"):
                    pod.reconcile(root)
                api.assert_not_called()
                entry["id"] = "recovered"
                studio.write(ledger, [entry])
                api.return_value = dict(
                    metadata=dict(
                        query=dict(podId="recovered"),
                        totals=dict(totalAmount=0.12),
                        uniquePodCount=1,
                        recordCount=1,
                    ),
                    records=[dict(timeBilledMs=300000)],
                )
                result = pod.reconcile(root)[0]
                self.assertIn("endTime=1970-01-04T00:00:00Z", api.call_args.args[1])
                self.assertIsNone(result["elapsed_s"])
                self.assertEqual(result["billed_s"], 300)
                self.assertEqual(studio.read(ledger)[0]["reserved_usd"], 0.25)

    def test_refusals(self):
        for key, val in (
            ("authorize_spend", False),
            ("budget_usd", 0.1),
            ("max_hourly_usd", 0.7),
            ("project_budget_usd", float("nan")),
            ("max_seconds", 99999),
        ):
            with patch.object(self.args, key, val), self.assertRaises(ValueError):
                pod.reserve(self.args, self.plan, 0)
        with self.assertRaises(ValueError):
            pod.reserve(self.args, self.plan, 0.9)
        with self.assertRaises(ValueError):
            pod.reserve(self.args, dict(self.plan, stock="NONE"), 0)
        self.assertGreater(pod.reserve(self.args, self.plan, 0), 1 / 6)

    def test_rejected_create_releases_budget_but_uncertain_create_blocks(self):
        self.args.project_budget_usd = 0.18  # Enough for one reservation.
        for outcome in (400, 402, 429, 408, 503, "timeout", "lost"):
            with self.subTest(outcome=outcome), tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp)
                folder = root / "studio"
                folder.mkdir()
                response = Mock(status_code=outcome if isinstance(outcome, int) else 200)
                response.json.return_value = {}
                with (
                    patch.object(pod, "pods", return_value=[]),
                    patch.object(pod, "inspect_cloud", return_value=self.plan),
                    patch.object(pod, "get_runpod_api_key", return_value="fixture"),
                    patch.object(pod.requests, "request", return_value=response) as request,
                ):
                    if outcome == "timeout":
                        request.side_effect = pod.requests.Timeout()
                    for _ in range(2):
                        with self.assertRaises(RuntimeError):
                            with pod.lease(self.args, folder, {}, time.monotonic() + 600):
                                self.fail("Unexpected lease")
                    entries = studio.read(root / "pod-receipts.json")
                    if outcome in (400, 402, 429):
                        self.assertEqual(len(entries), 2)
                        self.assertEqual(request.call_count, 2)
                        self.assertTrue(all(pod.rejected(e) for e in entries))
                        self.assertEqual(pod.reconcile(root), [])
                    else:
                        self.assertEqual(len(entries), 1)
                        self.assertEqual(request.call_count, 1)
                        self.assertEqual(entries[0]["status"], "pending")
                        self.assertGreater(entries[0]["reserved_usd"], 0)
                        with self.assertRaisesRegex(RuntimeError, "cleanup"):
                            pod.reconcile(root)
                        if outcome == 503:
                            receipt = entries[0]
                            result = pod.resolve(root, receipt["name"])
                            self.assertEqual(result["released_usd"], receipt["reserved_usd"])
                            self.assertEqual(pod.reconcile(root), [])
                            with self.assertRaisesRegex(RuntimeError, "HTTP 503"):
                                with pod.lease(self.args, folder, {}, time.monotonic() + 600):
                                    self.fail("Unexpected lease")
                            self.assertEqual(request.call_count, 2)

    def test_resolve_refuses_unsafe_or_incomplete_checks(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            ledger = root / "pod-receipts.json"
            entry = dict(name="studio-x", status="pending", reserved_usd=1)
            studio.write(ledger, [entry])
            first = {"pods": [], "pagination": {"hasNextPage": True, "nextCursor": "next"}}
            last = {"pods": [{"name": "studio-x"}], "pagination": {"hasNextPage": False}}
            for pages in ([first, last], [first, first], [TimeoutError()]):
                with patch.object(pod, "api", side_effect=pages), self.assertRaises((RuntimeError, TimeoutError)):
                    pod.resolve(root, "studio-x")
                self.assertEqual(studio.read(ledger), [entry])
            for change in (dict(name="studio-y"), dict(id="known"), dict(status="terminated"), dict(billed_usd=1)):
                studio.write(ledger, [entry | change])
                with patch.object(pod, "pods", return_value=[]), self.assertRaises(RuntimeError):
                    pod.resolve(root, "studio-x")
                self.assertEqual(studio.read(ledger), [entry | change])

    @unittest.skipUnless(hasattr(signal, "SIGHUP"), "POSIX hangup")
    def test_hangup_during_create_and_connected(self):
        script = """
import os, signal, sys, time
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0, "tools")
import blender_session as studio, blender_pod as pod
folder, phase = Path(sys.argv[1]), sys.argv[2]
def fake(method, path, body=None):
    if method == 'POST':
        fake.timer = body['stopAt']
        if phase == 'create':
            os.kill(os.getpid(), signal.SIGHUP)
        return {'id': 'test'}
    if method == 'PATCH':
        assert studio.read(folder.parent / 'pod-receipts.json')[0]['id'] == 'test'
    if method == 'GET':
        return dict(stopAt=fake.timer, cost=0.8, gpu=dict(id='NVIDIA GeForce RTX 4090', count=1),
                    ssh=dict(direct=dict(host='192.0.2.1', port=22)))
    if method == 'DELETE':
        (folder / 'deleted').write_text(path)
def run(args, folder):
    with pod.lease(args, folder, {}, time.monotonic() + 600):
        assert phase == 'connected'
        os.kill(os.getpid(), signal.SIGHUP)
studio.storage_notice = lambda: None  # (it scans the checkout, for longer than this test waits in a full one)
sys.argv = ['studio','start','test.blend','--cloud','runpod','--authorize-spend',
            '--max-seconds','600','--budget-usd','1','--project-budget-usd','1',
            '--max-hourly-usd','1','--image','test@sha256:'+'a'*64]
plan = dict(stock='HIGH',gpu_usd_h=0.8,model='NVIDIA GeForce RTX 4090')
with patch.object(studio,'serve',run), patch.object(studio,'session_dir',return_value=folder), \\
     patch.object(pod,'api',fake), patch.object(pod,'inspect_cloud',return_value=plan), \\
     patch.object(pod,'pods',return_value=[]), patch.object(pod.Pod,'connect'):
    studio.main()
"""
        for phase in ("create", "connected"):
            with self.subTest(phase=phase), tempfile.TemporaryDirectory() as tmp:
                folder = Path(tmp) / "studio"
                folder.mkdir()
                result = subprocess.run(
                    [sys.executable, "-c", script, str(folder), phase],
                    cwd=ROOT,
                    timeout=15,
                    capture_output=True,
                    text=True,
                )
                self.assertEqual(result.returncode, 128 + signal.SIGHUP, result.stderr)
                self.assertEqual((folder / "deleted").read_text(), "pods/test")
                receipt = studio.read(folder.parent / "pod-receipts.json")[0]
                self.assertEqual(receipt["status"], "terminated")

    def test_delete_retry_and_upload_timeout(self):
        with (
            patch.object(pod.time, "sleep"),
            patch.object(
                pod, "api", side_effect=[RuntimeError(), pod.ProviderError("DELETE", 503), {}]
            ) as api,
        ):
            pod.terminate("pods/test")
            self.assertEqual(api.call_count, 3)
        with (
            patch.object(pod, "api", side_effect=pod.ProviderError("DELETE", 404)),
            patch.object(pod, "pods", return_value=[dict(id="test")]) as listed,
        ):
            with self.assertRaises(pod.ProviderError):
                pod.terminate("pods/test")
            listed.return_value = []
            pod.terminate("pods/test")
        with tempfile.TemporaryDirectory() as tmp, patch.object(pod.subprocess, "run") as run:
            worker = pod.Pod("pods/test", Path(tmp), {}, time.monotonic() + 500, 1)
            worker.ssh = ["ssh"]
            worker.run("upload", source=Mock())
            self.assertTrue(120 < run.call_args.kwargs["timeout"] <= 500)
            worker.run("check")
            self.assertEqual(run.call_args.kwargs["timeout"], 120)

    def test_cleanup_and_reservation(self):
        for failure in ("patch", "rate", "timer", "ssh", "render", "delete", "late-key", None):
            with self.subTest(failure=failure), tempfile.TemporaryDirectory() as tmp:
                folder = Path(tmp) / "studio"
                folder.mkdir()
                calls = []
                self.args.temporary_key = failure is None

                def fake(method, path, body=None):
                    calls.append(method)
                    if (
                        method == "DELETE"
                        and failure == "delete"
                        or method == "PATCH"
                        and failure == "patch"
                    ):
                        raise RuntimeError("unavailable")
                    if method == "DELETE":
                        return {}
                    if path == "pods" and method == "GET":
                        return {"pods": [], "pagination": {"hasNextPage": False}}
                    if path.startswith("catalog"):
                        return {
                            "id": "NVIDIA GeForce RTX 4090",
                            "price": {"secure": 0.8},
                            "availability": "HIGH",
                        }
                    if method == "POST":
                        if self.args.temporary_key:
                            self.assertTrue(body["env"]["PUBLIC_KEY"].startswith("ssh-ed25519 "))
                        else:
                            self.assertNotIn("env", body)
                        fake.created_timer = body["stopAt"]
                        return {"id": "one"}
                    if method == "PATCH":
                        self.assertEqual(body["stopAt"], fake.created_timer)
                        fake.timer = body["stopAt"]
                        return {}
                    return {
                        "cost": 2 if failure == "rate" else 0.8,
                        "gpu": {"id": "NVIDIA GeForce RTX 4090", "count": 1},
                        "stopAt": None if failure == "timer" else fake.timer,
                        "ssh": {"direct": {"host": "192.0.2.1", "port": 2222}},
                    }

                connect_failure = RuntimeError() if failure == "ssh" else None
                if failure == "late-key":
                    connect_failure = [pod.HostNotReady(), None]

                def connect_worker(worker, direct):
                    worker.ssh = ["ssh"]

                if self.args.temporary_key:
                    connect_failure = connect_worker
                with (
                    patch.object(pod, "api", fake),
                    patch.object(pod.Pod, "connect", autospec=True, side_effect=connect_failure) as connect,
                    patch.object(pod.time, "sleep"),
                ):
                    try:
                        with pod.lease(self.args, folder, {}, time.monotonic() + 600) as remote:
                            if self.args.temporary_key:
                                identity = Path(remote.ssh[2])
                                self.assertTrue(identity.is_file())
                                self.assertIn("IdentityAgent=none", remote.ssh)
                            with self.assertRaises(RuntimeError):
                                with pod.lease(self.args, folder, {}, time.monotonic() + 600):
                                    self.fail()
                            if failure == "render":
                                raise RuntimeError()
                    except RuntimeError:
                        self.assertNotIn(failure, (None, "late-key"))
                    else:
                        self.assertIn(failure, (None, "late-key"))
                if self.args.temporary_key:
                    self.assertFalse(identity.exists())
                self.assertEqual(calls[-1], "DELETE")
                if failure == "late-key":
                    self.assertEqual(connect.call_count, 2)
                entry = json.loads((folder.parent / "pod-receipts.json").read_text())[0]
                self.assertEqual(
                    entry["status"], "cleanup required" if failure == "delete" else "terminated"
                )

    def test_host_key_readiness(self):
        with tempfile.TemporaryDirectory() as tmp:
            worker = pod.Pod("pods/id", Path(tmp), {}, time.monotonic() + 60, 1)
            direct = {"host": "192.0.2.1", "port": 2222}
            with (
                patch.object(pod, "get_runpod_api_key", return_value="secret"),
                patch.object(pod.requests, "request", return_value=Mock(status_code=409)),
            ):
                with self.assertRaises(pod.HostNotReady):
                    worker.connect(direct)
                with self.assertRaisesRegex(RuntimeError, "HTTP 409"):
                    pod.api("POST", "pods")
            with patch.object(pod, "api", return_value={"exitCode": 1, "stdout": ""}):
                with self.assertRaises(pod.HostNotReady):
                    worker.connect(direct)
            with patch.object(pod, "api", return_value={"exitCode": 0, "stdout": "bad key"}):
                with self.assertRaisesRegex(RuntimeError, "Cannot pin"):
                    worker.connect(direct)
            self.assertFalse((Path(tmp) / "known_hosts").exists())

    def test_orphan_on_later_page_and_stale_cursor(self):
        first = {"pods": [{"name": "other"}], "pagination": {"hasNextPage": True, "nextCursor": "a+b"}}
        last = {
            "pods": [{"name": "studio-x", "id": "one", "env": {"SECRET": "private"}}],
            "pagination": {"hasNextPage": False},
        }
        with patch.object(pod, "api", side_effect=[first, last]) as api:
            found = pod.pods()
            api.assert_called_with("GET", "pods?cursor=a%2Bb")
            self.assertEqual(found[0]["id"], "one")
            self.assertNotIn("env", found[0])
        with patch.object(pod, "api", return_value=first), self.assertRaises(RuntimeError):
            pod.pods()

    def test_response_secrets_stay_private(self):
        response = Mock(status_code=401, text="secret")
        with (
            patch.object(pod, "get_runpod_api_key", return_value="secret"),
            patch.object(pod.requests, "request", return_value=response),
        ):
            with self.assertRaises(RuntimeError) as error:
                pod.api("GET", "pods")
            self.assertNotIn("secret", str(error.exception))
