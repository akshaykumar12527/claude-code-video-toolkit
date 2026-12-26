"""Creative limits, saved evidence and speech timing. No provider or decoder needed."""

from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import Mock, patch

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(ROOT / "lib/blender"))
import blender_experiment as experiment
import blender_review as review
import blender_speech as speech
from visemes import SpeechTrack


class ReviewTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name) / "private"
        self.art = self.folder.parent / "frame.png"
        self.art.write_bytes(b"baseline")

    def step(self, op, **args):
        return review.update(self.folder, op, **args)

    def start(self, **args):
        settings = dict(
            baseline=self.art,
            objective="Check lip closure",
            minutes=10,
            iterations=8,
            patience=3,
            budget_cents=0,
        )
        return self.step("init", **(settings | args))

    def begin(self, cost=0):
        return self.step("begin", change="Compare A", reserve_cents=cost)

    def decide(self, n, result):
        return self.step(
            "review",
            take=n,
            decision=result,
            artifact=self.art,
            critique="A has a clean seal",
        )

    def test_restart_after_copy_before_journal_and_tamper(self):
        self.start()
        self.begin()
        with patch.object(review, "write", side_effect=OSError("interrupted")):
            self.assertRaises(OSError, self.decide, 1, "improve")
        self.assertEqual(self.step("status")["pending"], 1)
        result = self.decide(1, "improve")
        (self.folder / result["best"]["file"]).write_bytes(b"edited")
        self.assertRaises(ValueError, self.begin)
        self.assertIsNone(self.step("status")["pending"])

    def test_concurrent_writer_and_handoff(self):
        self.start()
        with review.lock(self.folder / ".review.lock"):
            self.assertRaises(RuntimeError, self.begin)
        self.begin()
        result = self.step(
            "review", take=1, decision="escalate", critique="Needs a new design"
        )
        self.assertEqual(result["stop_before_next"], "escalate")
        self.assertRaises(ValueError, self.begin)

    def test_local_sheet_stops_at_deadline_and_retains_first_result(self):
        self.start(iterations=1)
        state = dict(
            status="ready",
            revision="v1",
            cloud="local",
            run="abc",
            hourly_usd=0,
            worker={"pid": 7},
        )
        config = dict(frame=1, variants=[dict(name=n, edits={}) for n in ("A", "B")])

        def render(*args, **kwargs):
            path = self.folder / "review.json"
            journal = review.read(path)
            journal["deadline"] = 0
            review.write(path, journal)
            return {"images": [dict(pid=7, retries=0, path=str(self.art), frame=1)]}

        with (
            patch.object(experiment, "status_of", return_value=state),
            patch.object(experiment, "call", side_effect=render) as submit,
            patch.object(experiment, "contact_sheet") as sheet,
        ):
            state["cloud"] = "runpod"
            with self.assertRaises(ValueError):
                experiment.experiment(
                    self.folder, config, None, 1, review=self.folder, change="Turn"
                )
            self.assertEqual(self.step("status")["iterations"], 0)
            state["cloud"] = "local"
            out, report = experiment.experiment(
                self.folder, config, None, 1, review=self.folder, change="Turn"
            )
            self.assertEqual(review.read(out / "report.json")["take"], 1)
            self.assertTrue(report["interrupted"])
            self.assertEqual(len(report["results"]), 1)
            submit.assert_called_once()
            sheet.assert_called_once()
            self.assertEqual(self.step("status")["pending"], 1)

    def test_best_survives_plateau(self):
        self.start()
        self.assertRaises(ValueError, self.start)
        with self.assertRaises(ValueError):
            self.begin(1)
        for i, decision in enumerate(
            ("reject", "improve", "reject", "failed", "reject"), 1
        ):
            self.begin()
            self.art.write_bytes(str(i).encode())
            result = self.decide(i, decision)
        self.assertEqual(result["stop_before_next"], "plateau")
        self.assertEqual((self.folder / result["best"]["file"]).read_bytes(), b"2")
        self.assertEqual((self.folder / "take-000.png").read_bytes(), b"baseline")
        self.assertRaises(ValueError, self.begin)

    def test_reserve_once_before_work(self):
        self.start(budget_cents=5)
        for bad in (-1, 1.1, True, 6):
            self.assertRaises(ValueError, self.begin, bad)
        self.assertEqual(self.begin(2)["remaining_cents"], 3)
        self.assertRaises(ValueError, self.begin)
        self.assertRaises(ValueError, self.decide, 2, "accept")
        self.decide(1, "failed")
        self.assertRaises(ValueError, self.begin, 4)
        self.assertEqual(self.begin(3)["remaining_cents"], 0)
        self.assertEqual(self.decide(2, "improve")["stop_before_next"], "budget")
        self.assertRaises(ValueError, self.begin)

    def test_pending_across_deadline(self):
        with patch.object(review.time, "time", return_value=100):
            self.start(minutes=1)
            self.begin()
        with patch.object(review.time, "time", return_value=160):
            self.assertEqual(self.step("status")["pending"], 1)
            self.assertEqual(self.decide(1, "reject")["stop_before_next"], "deadline")
            self.assertRaises(ValueError, self.begin)

    def test_limits_and_final_decision(self):
        self.assertRaises(ValueError, self.start, patience=0)
        self.start(iterations=1)
        self.begin()
        self.assertEqual(self.decide(1, "improve")["stop_before_next"], "iterations")
        self.assertRaises(ValueError, self.begin)

    def test_accept_requires_evidence(self):
        self.start()
        self.begin()
        self.art.write_bytes(b"")
        self.assertRaises(ValueError, self.decide, 1, "accept")
        self.art.write_bytes(b"final")
        self.assertEqual(self.decide(1, "accept")["stop_before_next"], "accept")
        self.assertRaises(ValueError, self.begin)


class CueTests(unittest.TestCase):
    def test_subframe_closure_and_smooth_jaw(self):
        track = SpeechTrack([(0, "A"), (0.049, "M"), (0.1, "A")], 24, origin=11.2)
        self.assertEqual(track.weights(12), {"M": 1})
        self.assertGreater(track.jaw(12, {"M": 0, "A": 1}), 0)
        for f in [0, 11.6, 12, 12.5, 13, 14]:
            self.assertAlmostEqual(sum(track.weights(f).values()), 1)
        self.assertEqual(track.weights(20), {"A": 1})

    def test_bake_resets_unused_keys(self):
        track = SpeechTrack([(0, "R"), (1, "A")], 24)
        lip, teeth, idle = Mock(), Mock(), Mock()
        blocks = {"A": [lip, teeth], "W": [idle]}
        track.key_shapes(13, blocks)
        for block in (lip, teeth):
            self.assertAlmostEqual(block.value, 0.5)
            block.keyframe_insert.assert_called_once_with("value", frame=13)
        self.assertEqual(idle.value, 0)
        track.key_shapes(1, blocks)
        self.assertEqual(lip.value, 0)
        self.assertRaises(ValueError, track.key_shapes, 25, {})

    def test_bad_tracks(self):
        for cues in ([], [(0, "A"), (0, "M")], [(1, " ")], [(float("nan"), "R")]):
            self.assertRaises(ValueError, SpeechTrack, cues, 24)
        self.assertRaises(ValueError, SpeechTrack, [(0, "R")], 0)
        self.assertRaises(
            ValueError, SpeechTrack, [(0, "M"), (0.01, "B")], 24, seals=("M", "B")
        )

    def test_exact_phone_boundaries_survive_trim(self):
        # 1.15 - 1.10 rounds below the 50 ms hold threshold in binary.
        phones = [
            dict(phone="M", start=1.10, end=1.15),
            dict(phone="AW", start=1.15, end=1.25),
        ]
        for trim in (0, 0.0316875):
            result = speech.cues(phones, trim)
            self.assertEqual([pose for _, pose in result], ["M", "M", "A", "W"])
            track = SpeechTrack(result, 24, origin=60.533833 * 24 - 0.56)
            self.assertEqual(track.weights(1479), {"M": 1.0})

    def test_trim_glide_and_pause(self):
        phones = [
            dict(phone=p, start=a, end=b)
            for p, a, b in [
                ("SIL", 0, 0.1),
                ("B", 0.1, 0.2),
                ("AW", 0.2, 0.4),
                ("SIL", 0.4, 0.6),
            ]
        ]
        cues = speech.cues(phones, 0.1)
        self.assertEqual([name for _, name in cues], list("MMAWRR"))
        self.assertAlmostEqual(cues[0][0], 0.01)
        self.assertEqual(SpeechTrack(cues, 24).weights(12), {"R": 1})
        for trim in (-1, float("nan"), 0.41):
            self.assertRaises(ValueError, speech.cues, phones, trim)


class BlenderCuesTests(unittest.TestCase):
    def test_existing_fitted_keys_survive_and_speech_closes(self):
        import shutil
        import subprocess
        import textwrap

        blender = shutil.which("blender")
        if not blender:
            self.skipTest("Blender not installed")
        script = textwrap.dedent("""
            import bpy, sys
            from pathlib import Path
            from types import SimpleNamespace
            sys.path.insert(0, str(Path("lib/blender").resolve()))
            from acting import talk_cues

            def object_with_keys(names):
                bpy.ops.mesh.primitive_cube_add()
                obj = bpy.context.object
                for name in names:
                    obj.shape_key_add(name=name)
                return obj

            body = object_with_keys(["Basis", "smile", "jaw"])
            mouth = object_with_keys(["Basis", "open", "round"])
            old = body.data.shape_keys.key_blocks["smile"]
            old.value = 0.25
            actor = SimpleNamespace(body=body, mouth=mouth)
            talk_cues(actor, [(0, "R"), (.25, "A"), (.503, "M"), (.75, "W"), (1, "R")], 11, 24)
            for frame in (10, 17, 23, 29, 36):
                bpy.context.scene.frame_set(frame)
                a, b, j = (block.value for block in actor.talk_blocks)
                assert old.value == .25
                if frame == 17:
                    assert a > 1 and b == 0 and j > 0
                elif frame == 29:
                    assert b > .6 and a == 0 and j > 0
                else:
                    assert a == b == j == 0
            print("Speech keys checked")
        """)
        result = subprocess.run(
            [
                blender,
                "-b",
                "--factory-startup",
                "--disable-autoexec",
                "--python-exit-code",
                "1",
                "--python-expr",
                script,
            ],
            capture_output=True,
            text=True,
            timeout=60,
            cwd=ROOT,
        )
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("Speech keys checked", result.stdout)
