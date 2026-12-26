from pathlib import Path
import tempfile
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools"))
import unreal_pair as p


class Pair(unittest.TestCase):
    def test_budget(self):
        self.assertAlmostEqual(p.admission([dict(reserved_usd=1, billed_usd=0.2)]), 1)
        with self.assertRaises(ValueError):
            p.admission([dict(reserved_usd=2, billed_usd=3)])

    def test_independent_cleanup(self):
        entries = [
            dict(pair=key, status="allocated", name=str(i), id=str(i))
            for i, key in enumerate(["x", "y", "x"])
        ]
        with patch.object(p.c, "close", side_effect=[RuntimeError(), None]) as close:
            with self.assertRaisesRegex(RuntimeError, "Unresolved"):
                p.cleanup(entries, "x")
            self.assertEqual(
                [x.args[0]["id"] for x in close.call_args_list], ["0", "2"]
            )

    def test_second_create_failure(self):
        with tempfile.TemporaryDirectory() as work:
            folder = Path(work)
            p.c.write(folder / "inputs.json", dict(snapshot="a" * 64))
            ledger = folder / "ledger"
            p.c.write(ledger, [])
            identity = p.c.read(p.BASELINE)["render_id"]

            def allocate(args, entries, pair):
                if entries:
                    raise RuntimeError("no second worker")
                entries.append(
                    dict(pair=pair, id="one", name="first", status="allocated")
                )

            with (
                patch.object(p, "LEDGER", ledger),
                patch.object(p.ref.shot_plan, "identity", return_value=identity),
                patch.object(p.verify, "verify", return_value=dict(render_id=identity)),
                patch.object(
                    p.c, "quote", return_value=dict(stock="HIGH", gpu_usd_h=0.89)
                ),
                patch.object(p.c, "allocate", side_effect=allocate),
                patch.object(p.c, "close") as close,
            ):
                with self.assertRaisesRegex(RuntimeError, "no second"):
                    p.start(folder / "job", folder, "volume")
                close.assert_called_once()

    def test_coverage(self):
        frames = [
            story for label in p.pixels.BOUNDS for _, story in p.pixels.selection(label)
        ]
        self.assertEqual(sorted(frames), list(range(300)))

    def test_lossless_patch_and_tamper(self):
        from PIL import Image
        import base64

        pixels = p.pixels
        with (
            tempfile.TemporaryDirectory() as work,
            patch.object(pixels, "selection", return_value=[(0, 0)]),
        ):
            base = Path(work)
            dest = base / "result"
            dest.mkdir()
            image = Image.new("RGBA", (1920, 1080), (33, 44, 55, 255))
            image.save(base / "000000.png")
            image.putpixel((1919, 1079), (99, 23, 12, 16))
            image.save(base / "shot_0000.png")
            record = {
                "0": {
                    "sha": pixels.fingerprint(image),
                    "tiles": base64.b64encode(pixels.tiles(image)),
                }
            }
            mask = pixels.changes("wide", base, record)
            self.assertEqual(sum(mask), 1)
            data = pixels.patch("wide", base, mask)
            pixels.reconstruct("wide", base, dest, record, mask, data)
            self.assertEqual(
                pixels.load(dest / "shot_0000.png").tobytes(), image.tobytes()
            )
            record["0"]["sha"] = "0" * 64
            with self.assertRaisesRegex(ValueError, "digest"):
                pixels.reconstruct("wide", base, dest, record, mask, data)
            with self.assertRaisesRegex(ValueError, "patch"):
                pixels.reconstruct("wide", base, dest, record, mask, data[:-1])

    def test_ledger_resume_after_rename_and_late_result(self):
        import sqlite3, time
        from contextlib import closing

        with (
            tempfile.TemporaryDirectory() as work,
            closing(sqlite3.connect(":memory:")) as db,
        ):
            db.execute(
                "CREATE TABLE attempts(run,label,token PRIMARY KEY,worker,started,expires,state,receipt)"
            )
            folder = Path(work)
            e = dict(name="a", expires=time.time() + 1800)
            a = p.claim(db, "cold", "wide", e)
            (folder / a).mkdir()
            arcs = dict(wide="a", detail="b")
            with patch.object(p, "validate", return_value={"token": a}):
                self.assertEqual(
                    p.recover(db, folder, "cold", arcs)["wide"]["token"], a
                )
                b = p.claim(db, "cold", "detail", e)
                with self.assertRaisesRegex(RuntimeError, "leased"):
                    p.recover(db, folder, "cold", arcs)
                db.execute("UPDATE attempts SET expires=0 WHERE token=?", (b,))
                with self.assertRaisesRegex(ValueError, "Late"):
                    db.commit()
                    p.accept(db, folder, "detail", b, "b")
                self.assertEqual(set(p.recover(db, folder, "cold", arcs)), {"wide"})
                p.claim(db, "cold", "detail", e)
                with self.assertRaisesRegex(RuntimeError, "limit"):
                    p.claim(db, "cold", "detail", e)

    def test_pair_boot_observes_cancellation_and_provisioning_limit(self):
        import time

        with (
            tempfile.TemporaryDirectory() as tmp,
            patch.object(p.c, "remote", side_effect=AssertionError),
        ):
            cancel = Path(tmp) / "cancel"
            entry = dict(
                name="offline", started=time.time(), expires=time.time() + 3600
            )
            cancel.touch()
            with self.assertRaises(InterruptedError):
                p.c.boot(entry, b"", cancel=cancel)
            entry["started"] -= 1300
            with self.assertRaises(TimeoutError):
                p.c.boot(entry, b"", cancel=cancel)

    def test_reject_foreign_worker_or_same_site_before_creation(self):
        import argparse

        args = argparse.Namespace(
            take="a" * 64,
            volume="volume",
            max_seconds=3600,
            idle_timeout=900,
            data_center=["A"],
        )
        sibling = dict(
            name="first",
            pair="selected",
            status="allocated",
            id="pod",
            locations=["A"],
            take=args.take,
        )
        with (
            patch.object(
                p.c.provider, "pods", return_value=[dict(name="first", id="pod")]
            ),
            patch.object(p.c.provider, "api", side_effect=AssertionError),
        ):
            for pair in (None, "other", "selected"):
                with self.assertRaisesRegex(RuntimeError, "outstanding"):
                    p.c.allocate(args, [sibling], pair=pair)
            args.data_center = ["B"]
            sibling["id"] = "different"
            with self.assertRaisesRegex(RuntimeError, "outstanding"):
                p.c.allocate(args, [sibling], pair="selected")

    def test_collection_failure_does_not_skip_other_acceptance(self):
        def collect(root, base, e, label, arc, token, folder):
            if label == "wide":
                raise RuntimeError("transfer lost")

        arcs = {"wide": "one", "next": "two"}
        with (
            patch.object(p.c, "check", return_value="RUNNING"),
            patch.object(p, "claim", side_effect=["first", "second"]),
            patch.object(p, "launch"),
            patch.object(p, "collect", collect),
            patch.object(p, "accept") as accept,
        ):
            with self.assertRaisesRegex(RuntimeError, "transfer lost"):
                p.batch(
                    None, None, None, None, "cold", arcs, [("wide", {}), ("next", {})]
                )
            accept.assert_called_once_with(None, None, "next", "second", "two")
