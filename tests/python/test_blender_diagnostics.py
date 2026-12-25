"""Simulate Blender's background process output without a GPU or add-ons."""
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools"))
import blender_render


class CompilerDiagnostics(unittest.TestCase):
    def failure(self, output, reason=None):
        proc = MagicMock()
        proc.__enter__.return_value = proc
        proc.returncode = -6
        proc.stdout = output.splitlines(keepends=True)
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp)

            def launch(*args, **kwargs):
                if reason:
                    (out / "checks.json").write_text('{"spec_error":"unknown set"}')
                return proc

            with patch.object(blender_render, "find_blender", return_value="blender"), \
                 patch.object(blender_render, "blender_version", return_value=((5, 3, 0), "Blender")), \
                 patch.object(blender_render.subprocess, "Popen", side_effect=launch), \
                 self.assertRaises(RuntimeError) as caught:
                blender_render.run_compiler(out / "spec.json", out, "check", None, None)
            self.assertEqual((out / "blender-check.log").read_text(), output)
            return str(caught.exception)

    warning = "gpu.metal | WARNING Could not initialize Metal: no default Metal device available.\n"

    def test_warning_alone(self):
        message = self.failure(self.warning)
        self.assertIn("no default Metal device available", message)
        self.assertIn("exit -6", message)
        self.assertIn("blender-check.log", message)

    def test_addon_error_does_not_obscure_warning(self):
        message = self.failure("Error in startup extension\n" + self.warning)
        self.assertIn("Error in startup extension", message)
        self.assertIn("Check GPU access", message)

    def test_unrelated_failure(self):
        message = self.failure("RuntimeError: bad input\n")
        self.assertIn("bad input", message)
        self.assertNotIn("Metal", message)

    def test_spec_error_retains_priority(self):
        self.assertEqual("unknown set", self.failure(self.warning, reason=True))
