"""sync_timing.py --project: the tool runs from the toolkit root, as every other tool does."""
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
TOOL = ROOT / "tools" / "sync_timing.py"

CONFIG = """import type { ProductDemoConfig } from './types';
export const demoConfig: ProductDemoConfig = {
  product: { name: 'X', tagline: 'Y' },
  scenes: [
    { type: 'title', durationSeconds: 9, audioFile: 'scenes/01-title.mp3', content: { headline: 'X' } },
    { type: 'cta', durationSeconds: 3, audioFile: 'scenes/02-cta.mp3', content: { headline: 'Y' } },
  ],
};
"""


def tone(path: Path, seconds: float):
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", f"sine=frequency=220:duration={seconds}",
                    str(path)], check=True)


@unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"), "needs FFmpeg")
class ProjectOptionTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.project = Path(self.tmp.name) / "projects" / "demo"
        (self.project / "src" / "config").mkdir(parents=True)
        (self.project / "public" / "audio" / "scenes").mkdir(parents=True)
        self.config = self.project / "src" / "config" / "demo-config.ts"
        self.config.write_text(CONFIG, encoding="utf-8")
        tone(self.project / "public" / "audio" / "scenes" / "01-title.mp3", 2.0)
        tone(self.project / "public" / "audio" / "scenes" / "02-cta.mp3", 4.2)
        self.addCleanup(self.tmp.cleanup)

    def run_tool(self, *args, cwd):
        return subprocess.run([sys.executable, str(TOOL), *args], cwd=cwd, capture_output=True, text=True)

    def test_from_another_folder_the_project_is_named_and_its_config_is_updated(self):
        r = self.run_tool("--project", str(self.project), "--apply", cwd=self.tmp.name)
        self.assertEqual(r.returncode, 0, r.stderr)
        text = self.config.read_text(encoding="utf-8")
        self.assertIn("durationSeconds: 3, audioFile: 'scenes/01-title.mp3'", text)
        self.assertIn("durationSeconds: 6, audioFile: 'scenes/02-cta.mp3'", text)

    def test_without_a_project_the_message_says_how_to_name_one(self):
        r = self.run_tool(cwd=self.tmp.name)
        self.assertEqual(r.returncode, 1)
        self.assertIn("--project projects/<name>", r.stderr)

    def test_a_project_that_is_not_a_folder_is_refused(self):
        r = self.run_tool("--project", str(self.project / "nope"), cwd=self.tmp.name)
        self.assertEqual(r.returncode, 1)
        self.assertIn("is not a folder", r.stderr)


if __name__ == "__main__":
    unittest.main()
