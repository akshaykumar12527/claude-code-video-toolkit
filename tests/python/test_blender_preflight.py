from contextlib import ExitStack, nullcontext
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch, Mock

from test_blender_job import RenderJob, fixture
import blender_preflight as preflight
from blender_provider import plan
import requests


def reply(data, code=200):
    response = Mock(status_code=code)
    response.json.return_value = data
    return response


class PreflightTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.file = Path(tmp.name) / "private"
        stack = ExitStack()
        self.addCleanup(stack.close)
        stack.enter_context(patch.object(preflight, "CONFIG", self.file))
        stack.enter_context(patch.dict(os.environ, {}, clear=True))
        self.session = stack.enter_context(patch("requests.Session")).return_value.__enter__.return_value

    def recovery_settings(self):
        os.environ.update(SALAD_API_KEY="private-one", SALAD_ORGANIZATION="private-org",
                          SALAD_PROJECT="private-project", SALAD_RECOVERY_API_KEY="private-TWO=")

    def test_recovery_is_optional_and_offline(self):
        self.recovery_settings()
        self.assertTrue(preflight.check_recovery("salad")["ok"])
        self.assertFalse(preflight.check_recovery("vast", live=True)["ok"])
        del os.environ["SALAD_RECOVERY_API_KEY"]
        self.assertTrue(preflight.check("salad")["ok"])
        result = preflight.check_recovery("salad", live=True)
        self.assertEqual(result["missing"], ["SALAD_RECOVERY_API_KEY"])
        self.file.write_text("SALAD_RECOVERY_API_KEY=private-one\n")
        self.file.chmod(0o600)
        self.assertFalse(preflight.check_recovery("salad", live=True)["ok"])
        self.file.write_text("SALAD_RECOVERY_API_KEY=private-3\n")
        self.assertTrue(preflight.check_recovery("salad")["ok"])
        os.environ["SALAD_PROJECT"] = "../private"
        self.assertFalse(preflight.check_recovery("salad", live=True)["ok"])
        self.session.request.assert_not_called()

    def test_recovery_uses_two_isolated_reads(self):
        self.recovery_settings()
        with patch("requests.Session") as factory:
            clients = [Mock(), Mock()]
            factory.side_effect = [nullcontext(c) for c in clients]
            for client in clients:
                client.request.return_value = reply({"items": []})
                client.request.return_value.links = {}
            result = preflight.check_recovery("salad", live=True)
            self.assertTrue(result["ok"] and result["empty"])
            self.assertNotIn("private", json.dumps(result))
            for client, key in zip(clients, ["private-one", "private-TWO="]):
                self.assertFalse(client.trust_env)
                self.assertEqual(client.request.call_count, 1)
                args, kwargs = client.request.call_args
                self.assertEqual(args[0], "GET")
                self.assertTrue(args[1].endswith("/private-org/projects/private-project/containers"))
                self.assertEqual(kwargs["headers"], {"Salad-Api-Key": key})
                self.assertFalse(kwargs["allow_redirects"])

    def test_recovery_blocks_uncertain_inventory(self):
        self.recovery_settings()
        empty = reply({"items": []})
        empty.links = {}
        for payload, code, links in [
            ({"items": [{"id": "private", "name": "private"}]}, 200, {}),
            ({"items": []}, 200, {"next": "private"}),
            ({"items": []}, 403, {}),
            ({"items": [], "other": "private"}, 200, {}),
            ({"items": [None]}, 200, {}),
        ]:
            bad = reply(payload, code)
            bad.links = links
            self.session.request.side_effect = [empty, bad]
            result = preflight.check_recovery("salad", live=True)
            self.assertFalse(result["ok"])
            self.assertNotIn("private-one", json.dumps(result))
            self.assertNotIn("private-TWO", json.dumps(result))
        self.session.request.side_effect = requests.Timeout("private-one")
        result = preflight.check_recovery("salad", live=True)
        self.assertFalse(result["ok"])
        self.assertNotIn("private-one", json.dumps(result))

    def test_vast_recovery_optional(self):
        os.environ["VAST_API_KEY"] = "primary"
        self.assertTrue(preflight.check("vast")["ok"])
        self.assertEqual(preflight.check_recovery("vast", live=True)["missing"], ["VAST_RECOVERY_API_KEY"])
        os.environ["VAST_RECOVERY_API_KEY"] = "primary"
        self.assertFalse(preflight.check_recovery("vast", live=True)["ok"])
        os.environ["VAST_RECOVERY_API_KEY"] = "second"
        self.assertTrue(preflight.check_recovery("vast")["ok"])
        self.session.request.assert_not_called()

    def test_vast_recovery_read_access(self):
        os.environ.update(VAST_API_KEY="private-one", VAST_RECOVERY_API_KEY="private-two")
        with patch("requests.Session") as factory:
            clients = [Mock(), Mock()]
            factory.side_effect = [nullcontext(c) for c in clients]
            for client in clients:
                listing = reply(dict(success=True, instances=[], total_instances=0,
                                     instances_found=0, next_token=None))
                listing.links = {}
                client.request.side_effect = [reply(dict(id=12345678, api_key="private")), listing]
            result = preflight.check_recovery("vast", live=True)
            self.assertTrue(result["ok"] and result["empty"] and result["same_account"])
            self.assertNotIn("private", json.dumps(result))
            self.assertNotIn("12345678", json.dumps(result))
            for client, key in zip(clients, ["private-one", "private-two"]):
                self.assertFalse(client.trust_env)
                self.assertEqual(client.request.call_count, 2)
                for call, path in zip(client.request.call_args_list, ["/v0/users/current/", "/v1/instances/"]):
                    self.assertEqual(call.args, ("GET", "https://console.vast.ai/api" + path))
                    self.assertEqual(call.kwargs["headers"], {"Authorization": "Bearer " + key})
                    self.assertFalse(call.kwargs["allow_redirects"])

    def test_vast_recovery_uncertain(self):
        os.environ.update(VAST_API_KEY="private-one", VAST_RECOVERY_API_KEY="private-two")
        account = reply(dict(id=12345678))
        empty = dict(success=True, instances=[], total_instances=0, instances_found=0, next_token=None)
        listing = reply(empty)
        listing.links = {}
        for failure in [[reply(dict(id=12345679))], [reply({})], [reply(dict(id=True))],
                        [reply(dict(id=0))], [reply({}, 301)], [requests.Timeout("private")],
                        [account, reply(dict(empty, total_instances=1))],
                        [account, reply(dict(empty, total_instances=1, instances_found=1,
                                              instances=[dict(id=12, label="private")]))]]:
            if len(failure) == 2:
                failure[1].links = {}
            self.session.request.side_effect = [account, listing, *failure]
            result = preflight.check_recovery("vast", live=True)
            self.assertFalse(result["ok"])
            self.assertNotIn("same_account", result)
            self.assertNotIn("private", json.dumps(result))
            self.assertNotIn("123456", json.dumps(result))

    def test_isolated_settings(self):
        self.assertEqual(preflight.check("vast")["missing"], ["VAST_API_KEY"])
        self.file.write_text("VAST_API_KEY=private\n")
        self.file.chmod(0o600)
        self.assertTrue(preflight.check("vast")["ok"])
        self.assertFalse(preflight.check("salad")["ok"])
        if os.name == "posix":
            self.file.chmod(0o644)
            self.assertFalse(preflight.check("vast", live=True)["ok"])
        self.session.request.assert_not_called()

    def test_vast(self):
        os.environ["VAST_API_KEY"] = "private"
        self.session.request.return_value = reply(
            {"offers": [dict(gpu_name="RTX 4090", num_gpus=1, dph_total=0.4, host="private")]}
        )
        result = preflight.check("vast", live=True)
        self.assertEqual(result["min_usd_h"], 0.4)
        self.assertNotIn("private", json.dumps(result))
        call = self.session.request.call_args
        self.assertEqual(call.args, ("POST", "https://console.vast.ai/api/v0/bundles/"))
        self.assertFalse(call.kwargs["allow_redirects"])
        self.assertEqual(call.kwargs["json"]["type"], "on-demand")

        self.assertEqual(call.kwargs["json"]["limit"], 50)
        preflight._vast(self.session, "private", details=True)
        self.assertEqual(self.session.request.call_args.kwargs["json"]["limit"], 100)

    def test_salad(self):
        os.environ.update(SALAD_API_KEY="private", SALAD_ORGANIZATION="team", SALAD_PROJECT="../wrong")
        self.assertFalse(preflight.check("salad", live=True)["ok"])
        self.session.request.assert_not_called()
        os.environ["SALAD_PROJECT"] = "default"
        tiers = ["batch", "low", "medium", "high"]
        self.session.request.side_effect = [
            reply(dict(container_groups_quotas=dict(container_replicas_quota=50, container_replicas_used=0))),
            reply({"items": [{"name": "private"}]}),
            reply(
                dict(
                    items=[
                        dict(name="RTX 4090 Laptop (16 GB)"),
                        dict(
                            name="RTX 4090 (24 GB)",
                            id="desktop",
                            prices=[dict(priority=t, price=".3") for t in tiers],
                        ),
                    ]
                )
            ),
            reply({"available_gpu_" + t: 0 for t in tiers}),
        ]
        result = preflight.check("salad", live=True)
        self.assertEqual(result["tiers"]["batch"]["available"], 0)
        self.assertNotIn("private", json.dumps(result))
        calls = self.session.request.call_args_list
        self.assertEqual([c.args[0] for c in calls], ["GET", "GET", "GET", "POST"])
        self.assertEqual(calls[-1].kwargs["json"]["gpu_classes"], ["desktop"])
        self.assertEqual(calls[-1].kwargs["json"], {"gpu_classes": ["desktop"], "cpu": 2, "memory": 16384})

    def test_failures_hide_payloads(self):
        os.environ["VAST_API_KEY"] = "private"
        self.session.request.side_effect = [
            reply({"error": "private"}, 401),
            requests.Timeout("private"),
            reply({"offers": None}),
            reply({"offers": []}, 302),
        ]
        for _ in range(4):
            result = preflight.check("vast", live=True)
            self.assertFalse(result["ok"])
            self.assertNotIn("private", json.dumps(result))

    def test_local_only(self):
        args = fixture()
        args["execution"].update(
            providers=[], regions=[], budget_usd=0, max_hourly_usd=0, project_budget_usd=0
        )
        job = RenderJob.resolve(**args, frames=[1])
        result = plan(job, [dict(provider="runpod", region="EU")])
        self.assertIsNone(result["best"])
        self.assertIn("provider outside allowlist", result["rejected"][0]["reasons"])
        args["execution"]["project_budget_usd"] = 1
        with self.assertRaises(ValueError):
            RenderJob.resolve(**args, frames=[1])
