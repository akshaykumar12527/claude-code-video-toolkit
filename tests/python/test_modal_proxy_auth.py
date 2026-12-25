"""Modal endpoints need a proxy token, and the tools send it.

    uv run python -m unittest tests/python/test_modal_proxy_auth.py -v

Nothing here talks to Modal: the HTTP call is faked.
"""
from __future__ import annotations

import os
import re
import sys
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))

import cloud_gpu  # noqa: E402
import modal_setup as ms  # noqa: E402


class Response:
    def __init__(self, status_code, body=None, text=""):
        self.status_code, self._body, self.text = status_code, body or {}, text

    def json(self):
        return self._body


class EveryEndpointIsClosedTest(unittest.TestCase):
    def test_no_modal_app_has_a_web_endpoint_without_proxy_auth(self):
        apps = sorted((ROOT / "docker").glob("modal-*/app.py"))
        self.assertTrue(apps)
        opened = []
        for app in apps:
            for call in re.findall(r"@modal\.(?:fastapi_endpoint|web_endpoint|asgi_app|wsgi_app|web_server)\(([^)]*)\)",
                                   app.read_text(encoding="utf-8")):
                if "requires_proxy_auth=True" not in call:
                    opened.append(f"{app.parent.name}: ({call})")
        self.assertEqual(opened, [])

    def test_no_modal_app_evaluates_a_string(self):
        for app in (ROOT / "docker").glob("modal-*/app.py"):
            self.assertIsNone(re.search(r"\beval\(", app.read_text(encoding="utf-8")), app)


class TheToolsSendTheTokenTest(unittest.TestCase):
    def call(self, response, token=("wk-id", "secret")):
        with mock.patch.object(cloud_gpu.requests, "post", return_value=response) as post:
            result, _ = cloud_gpu._call_modal({"text": "x"}, "https://x.modal.run", *token)
        return result, post.call_args.kwargs["headers"]

    def test_the_token_goes_in_modals_two_headers(self):
        result, headers = self.call(Response(200, {"ok": True}))
        self.assertEqual(result, {"ok": True})
        self.assertEqual(headers["Modal-Key"], "wk-id")
        self.assertEqual(headers["Modal-Secret"], "secret")
        self.assertNotIn("Authorization", headers)

    def test_half_a_token_is_not_sent(self):
        _, headers = self.call(Response(200, {}), token=("wk-id", None))
        self.assertNotIn("Modal-Key", headers)
        self.assertNotIn("Modal-Secret", headers)

    def test_a_401_with_no_token_says_how_to_make_one(self):
        result, _ = self.call(Response(401, text="modal-http: missing credentials"), token=(None, None))
        self.assertIn("MODAL_PROXY_TOKEN_ID", result["error"])
        self.assertIn(cloud_gpu.MODAL_PROXY_TOKENS_URL, result["error"])

    def test_a_401_with_a_token_says_the_token_was_refused(self):
        result, _ = self.call(Response(401, text="modal-http: invalid credentials"))
        self.assertIn("refused", result["error"])
        self.assertNotIn("secret", result["error"].replace("MODAL_PROXY_TOKEN_SECRET", ""))

    def test_the_token_is_read_from_the_proxy_variables_not_the_account_ones(self):
        env = {"MODAL_PROXY_TOKEN_ID": "wk-id", "MODAL_PROXY_TOKEN_SECRET": "s",
               "MODAL_TOKEN_ID": "ak-account", "MODAL_TOKEN_SECRET": "as-account"}
        with mock.patch.dict(os.environ, env):
            config = cloud_gpu.get_provider_config("modal", "flux2")
        self.assertEqual((config["token_id"], config["token_secret"]), ("wk-id", "s"))


class SetupSaysWhenTheTokenIsMissingTest(unittest.TestCase):
    def note(self, saved, env=None):
        clean = {k: v for k, v in os.environ.items() if not k.startswith("MODAL_PROXY_")}
        with mock.patch.dict(os.environ, {**clean, **(env or {})}, clear=True), \
                mock.patch.object(ms, "read_env_value", side_effect=saved.get):
            return ms.proxy_token_note()

    def test_nothing_is_said_when_both_halves_are_saved(self):
        self.assertIsNone(self.note({"MODAL_PROXY_TOKEN_ID": "wk", "MODAL_PROXY_TOKEN_SECRET": "s"}))
        self.assertIsNone(self.note({}, env={"MODAL_PROXY_TOKEN_ID": "wk", "MODAL_PROXY_TOKEN_SECRET": "s"}))

    def test_the_missing_half_is_named(self):
        note = self.note({"MODAL_PROXY_TOKEN_ID": "wk"})
        self.assertIn("MODAL_PROXY_TOKEN_SECRET not in .env", note)
        self.assertIn(cloud_gpu.MODAL_PROXY_TOKENS_URL, note)


if __name__ == "__main__":
    unittest.main()
