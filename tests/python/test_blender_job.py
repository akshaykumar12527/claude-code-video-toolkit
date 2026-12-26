"""Offline batch contract tests with synthetic compiler reports."""

import dataclasses
import json
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools"))
from blender_job import RenderJob


def fixture():
    checks = dict(passed=True, fps=24, resolution=[1920, 1080], alpha=True, engine="CYCLES",
                  blender="5.3.0", frames=5400, shots=[
                      dict(id="wide", passed=True, frames=[1, 2000]),
                      dict(id="close", passed=True, camera="Portrait", frames=[2001, 5400]),
                  ])
    inputs = dict(scene="Scene", blend="scene.blend", source_sha256="a" * 64, image_sha256="b" * 64,
                  files={"scene.blend": "c" * 64, "textures/oak.png": "d" * 64},
                  toolkit_revision="7e38d7a", compiler_version="1", blender_version="5.3.0",
                  blender_build="02f0899d78e3", independence="independent")
    settings = dict(scale=100, samples=128, adaptive=True, threshold=0.01, seed=0, animated_seed=False,
                    denoiser="OPENIMAGEDENOISE", view="Standard", look="None", exposure=-0.9,
                    gamma=1, motion_blur=True, format="PNG", depth=16)
    execution = dict(destination="frames", providers=["runpod"], regions=["EU"], strategy="balanced",
                     sensitivity="private", backends=["OPTIX", "CUDA"], vram_gib=16, ram_gib=32,
                     cpu_cores=2, max_workers=2, batch_size=3, max_hourly_usd=1, budget_usd=2,
                     project_budget_usd=8, max_seconds=600, provision_seconds=120,
                     idle_seconds=30, lease_seconds=60, max_retries=0)
    return dict(checks=checks, project="test", inputs=inputs, settings=settings, execution=execution)


class RenderJobTests(unittest.TestCase):
    def setUp(self):
        self.args = fixture()
        self.job = RenderJob.resolve(**self.args, frames=[1, 2000, 2001, 5400])

    def test_long_timeline_and_camera(self):
        doc = RenderJob.resolve(**self.args).to_dict()
        self.assertEqual(doc["frames"], list(range(1, 5401)))
        picture = doc["picture"]
        self.assertEqual(picture["fps"], 24)
        self.assertEqual(picture["samples"], 128)
        self.assertEqual([s["camera"] for s in picture["shots"]], ["wide", "Portrait"])
        self.assertTrue(picture["alpha"])

    def test_skip_built_only_without_renumbering(self):
        self.args["checks"]["shots"][0]["built_only"] = True
        self.assertEqual(RenderJob.resolve(**self.args).to_dict()["frames"], list(range(2001, 5401)))
        with self.assertRaises(ValueError):
            RenderJob.resolve(**self.args, frames=[1])

    def test_failed_checks_partial_timeline_and_wrong_build(self):
        for key, value in (("engine", "BLENDER_EEVEE"), ("passed", False), ("fps", 0),
                           ("frames", 5401), ("blender", "5.2"), ("resolution", [960])):
            with self.subTest(key=key), self.assertRaises(ValueError):
                args = fixture()
                args["checks"][key] = value
                RenderJob.resolve(**args)
        for span in ([2000, 5400], [2002, 5400], [2001, 2000], [True, 5400]):
            with self.subTest(span=span), self.assertRaises(ValueError):
                self.args["checks"]["shots"][1]["frames"] = span
                RenderJob.resolve(**self.args)

    def test_invalid_frame_selection(self):
        for frames in ([], [0], [1, 1], [1, False], [5401], [3, 2], [1.0]):
            with self.subTest(frames=frames), self.assertRaises(ValueError):
                RenderJob.resolve(**self.args, frames=frames)

    def test_canonical_round_trip_and_immutable_snapshot(self):
        doc = self.job.to_dict()
        self.assertEqual(RenderJob(json.dumps(doc, indent=2)), self.job)
        self.args["inputs"]["files"].clear()
        doc["picture"]["samples"] = 1
        self.assertEqual(self.job.to_dict()["picture"]["samples"], 128)
        self.assertEqual(len(self.job.to_dict()["inputs"]["files"]), 2)
        with self.assertRaises(dataclasses.FrozenInstanceError):
            self.job.json_text = "{}"

    def test_provider_and_subset_do_not_change_picture(self):
        self.args["execution"].update(providers=["vast"], strategy="manual", gpu="4090",
                                      max_workers=1, budget_usd=1, backends=["CUDA"])
        self.args["settings"]["gamma"] = 1.0
        other = RenderJob.resolve(**self.args, frames=[2001])
        self.assertNotEqual(other.to_dict()["id"], self.job.to_dict()["id"])
        self.assertEqual(other.picture_hash, self.job.picture_hash)

    def test_changed_content_or_settings_invalidates_picture(self):
        for key, value in (("samples", 256), ("seed", 7), ("motion_blur", False), ("denoiser", "NONE")):
            args = fixture()
            args["settings"][key] = value
            self.assertNotEqual(RenderJob.resolve(**args, frames=[1]).picture_hash, self.job.picture_hash)
        for name in self.args["inputs"]["files"]:
            args = fixture()
            args["inputs"]["files"][name] = "f" * 64
            self.assertNotEqual(RenderJob.resolve(**args, frames=[1]).picture_hash, self.job.picture_hash)

    def test_revalidate_persisted_documents(self):
        for key, value in (("version", 2), ("id", "bad"), ("created", "2026-01-01"), ("unexpected", True)):
            with self.subTest(key=key), self.assertRaises(ValueError):
                RenderJob(json.dumps({**self.job.to_dict(), key: value}))
        with self.assertRaisesRegex(ValueError, "Duplicate"):
            RenderJob(self.job.json_text.replace('"samples":128', '"samples":64,"samples":128'))

    def test_limits_and_deadline(self):
        for key, value in (("max_workers", True), ("max_seconds", 0), ("budget_usd", 9),
                           ("budget_usd", float("nan")), ("project_budget_usd", float("inf")),
                           ("max_hourly_usd", -1), ("max_retries", -1), ("lease_seconds", 0),
                           ("strategy", "manual"), ("backends", ["CPU"]), ("providers", []),
                           ("regions", []), ("deadline", "2000-01-01T00:00:00Z")):
            with self.subTest(key=key), self.assertRaises(ValueError):
                doc = self.job.to_dict()
                doc["execution"][key] = value
                RenderJob(json.dumps(doc))

    def test_asset_contract_and_simulation(self):
        for name in ("../secret.png", "/x.blend", "x\\y.png", "a//b.png", "run.py", ".env"):
            with self.subTest(name=name), self.assertRaises(ValueError):
                args = fixture()
                args["inputs"]["files"][name] = "a" * 64
                RenderJob.resolve(**args, frames=[1])
        for files in ({}, {"scene.blend": "short"}):
            with self.assertRaises(ValueError):
                self.args["inputs"]["files"] = files
                RenderJob.resolve(**self.args, frames=[1])
        args = fixture()
        args["inputs"]["independence"] = "sequential"
        with self.assertRaises(ValueError):
            RenderJob.resolve(**args, frames=[1])
        args["inputs"]["independence"] = "baked"
        RenderJob.resolve(**args, frames=[1])

    def test_cannot_override_report(self):
        self.args["settings"]["fps"] = 30
        with self.assertRaises(ValueError):
            RenderJob.resolve(**self.args)

    def test_blender_clamping_is_rejected(self):
        for key, value in (("scale", 32768), ("fps", 32768), ("gamma", 6), ("samples", 16777217),
                           ("exposure", -33), ("seed", 2**31), ("threshold", 2), ("resolution", [1, 1])):
            with self.subTest(key=key), self.assertRaises(ValueError):
                doc = self.job.to_dict()
                doc["picture"][key] = value
                RenderJob(json.dumps(doc))

    def test_timestamp_requires_utc_and_time(self):
        for timestamp in ("2026-01-01Z", "2026-01-01T10:00:00+01:00", "2026-02-30T00:00:00Z"):
            with self.subTest(timestamp=timestamp), self.assertRaises(ValueError):
                doc = self.job.to_dict()
                doc["created"] = timestamp
                RenderJob(json.dumps(doc))
