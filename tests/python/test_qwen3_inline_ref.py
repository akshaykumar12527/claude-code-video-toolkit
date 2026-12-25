"""A voice clone whose reference upload fails sends a small sample inline (ref_audio_base64), and only warns about a
public file host when the sample actually went to one."""
import base64
import io
import sys
import tempfile
import unittest
from contextlib import redirect_stderr
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))
import qwen3_tts  # noqa: E402
import cloud_gpu  # noqa: E402


class InlineReference(unittest.TestCase):
    def clone(self, upload, size=1000):
        ref = Path(tempfile.mkdtemp()) / "ref.wav"
        ref.write_bytes(b"\0" * size)
        sent = {}

        def endpoint(**kw):
            sent.update(kw["payload"]["input"])
            return {"error": "stop here"}, 0.0

        err = io.StringIO()
        with mock.patch.object(qwen3_tts, "upload_to_storage", return_value=upload), \
             mock.patch.object(qwen3_tts, "get_r2_payload_config", return_value=None), \
             mock.patch.object(cloud_gpu, "call_cloud_endpoint", side_effect=endpoint), redirect_stderr(err):
            result = qwen3_tts.generate_audio("Hello", str(ref.with_suffix(".mp3")), ref_audio=str(ref),
                                              ref_text="Hello", verbose=False)
        return result, sent, err.getvalue(), ref

    def test_a_failed_upload_sends_the_sample_inline_without_the_public_host_warning(self):
        result, sent, err, ref = self.clone((None, None))
        self.assertEqual(sent["ref_audio_base64"], base64.b64encode(ref.read_bytes()).decode())
        self.assertNotIn("ref_audio_url", sent)
        self.assertNotIn("public temporary file host", err)

    def test_a_large_sample_that_fails_to_upload_still_fails(self):
        result, sent, _, _ = self.clone((None, None), size=3_000_001)
        self.assertFalse(result["success"])
        self.assertEqual(sent, {})

    def test_an_upload_to_a_public_host_still_warns(self):
        _, sent, err, _ = self.clone(("https://host.example/ref.wav", None))
        self.assertEqual(sent["ref_audio_url"], "https://host.example/ref.wav")
        self.assertIn("public temporary file host", err)


if __name__ == "__main__":
    unittest.main()
