"""Public diagnostic packaging only. No account, editor or rental."""

import base64
from datetime import datetime, timezone
from pathlib import Path
import sys
import unittest
import zlib

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "examples/unreal-studio"))
import salad_probe as probe


class SaladProbe(unittest.TestCase):
    def test_schedule_rolls_over_utc_midnight_without_scale_up(self):
        deadline = datetime(2026, 12, 31, 23, 59, tzinfo=timezone.utc).timestamp()
        actions = probe.shutdown_actions(deadline)
        self.assertEqual(len(actions), 7)
        self.assertEqual(actions[0]["schedule"], "59 23 * * *")
        self.assertEqual(actions[1]["schedule"], "0 0 * * *")
        self.assertEqual(actions[-1]["schedule"], "29 0 * * *")
        self.assertTrue(all(action["replicas"] == 0 for action in actions))

    def test_command_round_trip(self):
        for dzn in (False, True):
            with self.subTest(dzn=dzn):
                command = probe.command(dzn)
                self.assertEqual(command[:4], ["timeout", "-k", "5", "240"])
                self.assertLessEqual(len(command), 100)
                self.assertTrue(all(0 < len(s) <= 1000 and "\n" not in s for s in command))
                first = 9 if dzn else 7
                source = zlib.decompress(base64.b64decode("".join(command[first:]), validate=True))
                compile(source, "<public>", "exec")
                self.assertIn(b"def draw(adapter):", source)
                self.assertIn(b"hardware=hw and not translated", source)
                self.assertNotIn(b"SALAD_API_KEY", source)
                self.assertEqual("vulkan-dzn" in " ".join(command), dzn)

    def test_driver_failure_prevents_python_install(self):
        import json
        import os
        from types import SimpleNamespace
        from unittest.mock import patch

        calls = []

        def run(cmd, **kwargs):
            calls.append(cmd)
            return SimpleNamespace(returncode=1, stdout="ERROR no device")

        with (patch.dict(os.environ, VK_DRIVER_FILES="/usr/share/vulkan/icd.d/dzn_icd.json"),
              patch("shutil.which", return_value=None),
              patch("tempfile.mkdtemp", return_value="/tmp"),
              patch("ctypes.CDLL", side_effect=OSError),
              patch("subprocess.run", side_effect=run),
              patch("builtins.print") as output):
            exec(probe.SETUP, {"json": json})
        self.assertEqual([cmd[0] for cmd in calls], ["pacman", "vulkaninfo"])
        self.assertIn('U8 {"failure":"vulkaninfo"}', [c.args[0] for c in output.call_args_list])

    def test_new_package_directory_is_discovered_after_install(self):
        import json
        import os
        import tempfile
        from types import SimpleNamespace
        from unittest.mock import patch

        with tempfile.TemporaryDirectory() as work:
            folder = Path(work) / "packages"

            def run(cmd, **kwargs):
                if "pip" in cmd:
                    folder.mkdir()
                    (folder / "wgpu.py").write_text(
                        "class gpu:\n    @staticmethod\n    def enumerate_adapters_sync(): return []\n"
                    )
                return SimpleNamespace(returncode=0, stdout="")

            env = dict(VK_DRIVER_FILES="/usr/share/vulkan/icd.d/dzn_icd.json",
                       PIP_TARGET=str(folder))
            with (patch.dict(os.environ, env), patch("shutil.which", return_value=None),
                  patch("tempfile.mkdtemp", return_value=work),
                  patch("ctypes.CDLL", side_effect=OSError),
                  patch("subprocess.run", side_effect=run),
                  patch.object(sys, "path", sys.path.copy()),
                  patch.dict(sys.path_importer_cache, {str(folder): None}),
                  patch.dict(sys.modules), patch("builtins.print")):
                sys.modules.pop("wgpu", None)
                exec(probe.SETUP, {"json": json})
                self.assertEqual(Path(sys.modules["wgpu"].__file__), folder / "wgpu.py")
