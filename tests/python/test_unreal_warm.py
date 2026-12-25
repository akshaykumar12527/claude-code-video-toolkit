from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "examples/unreal-studio"))
import warm_client as client
import warm_series as w
import warm_delivery as delivery


class Warm(unittest.TestCase):
    def test_schedule(self):
        self.assertEqual(len({w.shot(i) for i in range(60)}), 60)
        for i in range(60):
            label, start, story = w.shot(i)
            lo, hi = w.bounds(i)
            self.assertTrue(0 <= lo <= start < start + 30 <= hi <= 150)
            self.assertTrue(set(range(story, story + 30)) <=
                            {s for _, s in w.px.selection(label)})
        for bad in (-1, 60, True, 3.2):
            with self.assertRaises(ValueError):
                w.shot(bad)

    def test_exact_patches_and_false_cache_hit(self):
        original = w.px.Image.new("RGBA", (1920, 1080))
        changed = original.copy()
        changed.putpixel((1919, 1079), (0, 255, 0, 255))
        ref = w.px.tiles(original)
        data = w.encode(changed, ref)
        sha = w.px.fingerprint(changed)
        self.assertEqual(w.decode(original.copy(), data, sha), 1)
        for bad in (w.encode(original, ref), data[:-1], data + b"x", b"\2" + data[1:]):
            with self.assertRaises(ValueError):
                w.decode(original.copy(), bad, sha)

    def test_recovery_never_dispatches_existing_claim(self):
        with tempfile.TemporaryDirectory() as work:
            root = Path(work)
            inputs = dict(snapshot="take", arcs={"wide": "Arc_" + "a" * 10})
            job = dict(inputs=inputs, name="worker")
            entry = dict(status="ready", expires=1e12, take="take")
            token = "b" * 32
            client.c.write(root / "00.json", dict(name="worker", token=token))
            with (
                patch.object(client, "ROOT", root),
                patch.object(client.p.ref.shot_plan, "identity",
                             return_value=client.c.read(client.p.BASELINE)["render_id"]),
                patch.object(client.c, "remote") as remote,
                patch.object(client.p, "result", side_effect=TimeoutError) as result,
            ):
                with self.assertRaises(TimeoutError):
                    client.run(job, entry, 10)
                result.assert_called_once_with(root, entry, token, "patch")
                remote.assert_not_called()
                (root / "cancel").touch()
                with self.assertRaises(InterruptedError):
                    client.run(job, entry, 10)

    def test_audio(self):
        sound = delivery.np.zeros(480000)
        sound[48000::48000] = 9000
        self.assertEqual(delivery.check_sound(sound, 10), 0)
        sound[48000] = 0
        with self.assertRaises(ValueError):
            delivery.check_sound(sound, 10)
        sound[49999] = 9000
        with self.assertRaises(ValueError):
            delivery.check_sound(sound, 10)

    def test_projection_charges_repeated_startup(self):
        from warm_report import projection
        result = projection(5, 700, 30, 1)
        self.assertEqual(result["capacity"], 79)
        self.assertEqual(result["leases"], 4)
        self.assertEqual(result["estimated_seconds"], 11800)
        with self.assertRaises(ValueError):
            projection(1, 3090, 30, 1)

    def test_unpack_rejects_mismatched_metadata_and_pixels(self):
        original = w.px.Image.new("RGBA", (1920, 1080))
        changed = original.copy()
        changed.putpixel((0, 0), (129, 0, 0, 0))
        data = w.zlib.compress(w.encode(changed, w.px.tiles(original)))
        header = dict(token="a", index=0, arc="wide", label="wide", bounds=w.bounds(0),
                      begin=0, end=1, packed=2,
                      frames=[[j, len(data), w.px.fingerprint(changed)] for j in range(30)])
        for override in (dict(token="b"), dict(bounds=[0, 33]), {}):
            packet = w.json.dumps(dict(header, **override)).encode() + b"\n" + data * 30
            message = "Unexpected result" if override else "Outside U2 tolerance"
            with patch.object(w.px, "load", return_value=original), self.assertRaisesRegex(
                ValueError, message
            ):
                client.unpack(packet, "a", 0, "wide", Path("."))

    def test_preserve_delivery(self):
        with tempfile.TemporaryDirectory() as work, patch.object(delivery, "ROOT", Path(work)):
            (Path(work) / "series-10.json").touch()
            with self.assertRaises(FileExistsError):
                delivery.deliver(10)
