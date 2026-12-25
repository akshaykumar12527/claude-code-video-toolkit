"""Reconcile published Blender session and request measurements offline."""

import importlib.util
from pathlib import Path
import tempfile
import unittest

folder = Path(__file__).resolve().parents[2] / "docs/blender/benchmarks"
spec = importlib.util.spec_from_file_location("blender_costs", folder / "costs.py")
costs = importlib.util.module_from_spec(spec)
spec.loader.exec_module(costs)


class BlenderCostTests(unittest.TestCase):
    def test_complete_sessions_include_the_return_and_cleanup(self):
        results = costs.landscape(folder)
        self.assertAlmostEqual(results["M4 CPU"]["session_s"], 1359.92, places=2)
        self.assertAlmostEqual(results["RTX 4090"]["session_s"], 186.13, places=2)
        self.assertAlmostEqual(results["RTX 5090"]["session_s"], 148.74, places=2)
        batch = results["RTX 5090 batch"]
        self.assertAlmostEqual(batch["session_s"], 1063.69, places=2)
        self.assertAlmostEqual(batch["other_request_s"], 167.16, places=2)
        self.assertAlmostEqual(batch["posted_per_request_usd"] * 168, .410629)

    def test_two_failed_leases_change_the_portrait_comparison(self):
        data = costs.portrait(folder)
        self.assertAlmostEqual(data["success_savings_s"], 30.22, places=2)
        self.assertAlmostEqual(data["extra_s_including_failures"], 455.79, places=2)
        self.assertAlmostEqual(data["posted_per_image_usd"] * 14, .282)
        self.assertAlmostEqual(data["billed_s"], 727.661)

    def test_partial_batch_does_not_count_as_complete(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "sessions.csv").write_bytes((folder / "sessions.csv").read_bytes())
            rows = (folder / "cycles-1080.csv").read_text().splitlines()
            (root / "cycles-1080.csv").write_text("\n".join(rows[:-1]))
            with self.assertRaisesRegex(ValueError, "sequence"):
                costs.landscape(root)

    def test_compare_eight_fits_and_include_the_unproductive_lease(self):
        data = costs.head_views(folder)
        self.assertAlmostEqual(data["max_pair_mae"], .033395182)
        self.assertAlmostEqual(data["cloud_a_fit_s"], 446.352, places=3)
        self.assertAlmostEqual(data["cloud_a_sheet_s"], 137.959, places=3)
        self.assertAlmostEqual(data["cloud_b_fit_s"], 403.630, places=3)
        self.assertAlmostEqual(data["cloud_extra_s_matched"], 686.932 - data["local_a_elapsed_s"])
        self.assertAlmostEqual(data["local_a_elapsed_s"], 315.366024, places=3)
        estimate = (66.110 + 686.932 + 588.514) * .894464286 / 3600
        self.assertAlmostEqual(data["all_leases_estimated_usd"], estimate)
        self.assertAlmostEqual(data["estimated_usd_per_cloud_image"] * 84, estimate)

    def test_head_counts_and_stage_clocks_have_to_agree(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for name in ("head-runs.csv", "head-views.csv"):
                (root / name).write_bytes((folder / name).read_bytes())
            text = (root / "head-views.csv").read_text()
            for old, new, why in [
                ("Cloud A,1,6,", "Cloud A,1,5,", "six views"),
                ("Cloud A,1,6,", "Cloud A,2,6,", "six views"),
                ("Cloud B,1,6,", "Cloud B,1,6,999", "Stages exceed"),
                ("Local A,1,6,28.784406,", "Local A,1,6,nan,", "Stages exceed"),
            ]:
                with self.subTest(case=new), self.assertRaisesRegex(ValueError, why):
                    (root / "head-views.csv").write_text(text.replace(old, new, 1))
                    costs.head_views(root)
            (root / "head-views.csv").write_text(text)
            runs = (root / "head-runs.csv").read_text()
            (root / "head-runs.csv").write_text(runs.replace("Cloud A,lease,", "Cloud A,process,"))
            with self.assertRaisesRegex(ValueError, "clock type"):
                costs.head_views(root)
