import math
import os
from pathlib import Path
import sys
import tarfile
import tempfile
from types import SimpleNamespace
import unittest
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "lib/unreal_studio"))
import foliage


class FoliageTest(unittest.TestCase):
    def test_mirrored_placement_lands_every_point_where_the_mirrored_mesh_does(self):
        a, b = 0.7, 0.3
        turn = [[math.cos(a), -math.sin(a), 0], [math.sin(a), math.cos(a), 0], [0, 0, 1]]
        lean = [[1, 0, 0], [0, math.cos(b), -math.sin(b)], [0, math.sin(b), math.cos(b)]]
        both = [[sum(turn[r][k] * lean[k][c] for k in range(3)) for c in range(3)] for r in range(3)]
        at, scale, point = (4, 3, 0.5), (1.2, 0.8, 2), (0.3, -0.6, 1.1)
        size = [p * s for p, s in zip(point, scale)]
        world = [at[r] + sum(both[r][k] * size[k] for k in range(3)) for r in range(3)]
        row = foliage.unreal_row(at, both, scale)
        local = [100 * v * s for v, s in zip((point[0], -point[1], point[2]), row[12:])]
        placed = [row[r] + sum(row[3 + 3 * k + r] * local[k] for k in range(3)) for r in range(3)]
        for got, want in zip(placed, (100 * world[0], -100 * world[1], 100 * world[2])):
            self.assertAlmostEqual(got, want, places=6)

    def test_pack_leaves_out_mac_sidecars_and_refuses_links(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "pack"
            (root / "sub").mkdir(parents=True)
            (root / ".git").mkdir()
            for name in ("fern.fbx", "._fern.fbx", ".DS_Store", "sub/bark.jpg", "sub/._bark.jpg", ".git/config"):
                (root / name).write_bytes(name.encode())
            out = Path(tmp) / "pack.tar"
            self.assertEqual(foliage.pack(root, out), ["fern.fbx", "sub/bark.jpg"])
            with tarfile.open(out) as tar:
                self.assertEqual(tar.getnames(), ["fern.fbx", "sub/bark.jpg"])
                self.assertEqual(tar.extractfile("sub/bark.jpg").read(), b"sub/bark.jpg")
            with self.assertRaises(ValueError):
                foliage.pack(root, root / "sub/pack.tar")
            before = out.read_bytes()
            with self.assertRaises(ValueError):
                foliage.pack(Path(tmp) / "missing", out)
            self.assertEqual(out.read_bytes(), before)
            try:
                (root / "link.fbx").symlink_to(root / "fern.fbx")
            except OSError:
                return
            with self.assertRaises(ValueError):
                foliage.pack(root, out)
            self.assertEqual(out.read_bytes(), before)
            self.assertEqual(list(Path(tmp).glob("*.part")), [])

    def test_pack_stops_when_a_folder_cannot_be_read(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "pack"
            (root / "sub").mkdir(parents=True)
            out = Path(tmp) / "pack.tar"
            out.write_bytes(b"last good")
            scan = os.scandir

            def locked(path):
                if Path(path).name == "sub":
                    raise PermissionError("locked")
                return scan(path)

            with mock.patch("os.scandir", locked), self.assertRaises(PermissionError):
                foliage.pack(root, out)
            self.assertEqual(out.read_bytes(), b"last good")

    @unittest.skipUnless(os.name == "nt", "Junctions are a Windows feature")
    def test_pack_refuses_a_windows_junction(self):
        import _winapi

        with tempfile.TemporaryDirectory() as tmp:
            root, other = Path(tmp) / "pack", Path(tmp) / "private"
            root.mkdir()
            other.mkdir()
            (other / "notes.txt").write_bytes(b"private")
            _winapi.CreateJunction(str(other), str(root / "linked"))
            with self.assertRaises(ValueError):
                foliage.pack(root, Path(tmp) / "pack.tar")

    def test_pack_never_writes_through_a_hard_link_to_an_asset(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "pack"
            root.mkdir()
            (root / "fern.fbx").write_bytes(b"fern")
            out = Path(tmp) / "pack.tar"
            try:
                os.link(root / "fern.fbx", out)
            except OSError:
                self.skipTest("No hard links here")
            foliage.pack(root, out)
            self.assertEqual((root / "fern.fbx").read_bytes(), b"fern")

    def test_wind_goes_to_the_world_that_is_rendering(self):
        def thing(path):
            seen = []
            return SimpleNamespace(
                get_path_name=lambda: path, update_wind_parameters=seen.append, seen=seen)

        class Values(dict):
            set_editor_property = dict.__setitem__

        stage = thing("/Game/Stage.Stage:Wind_0")
        copy = thing("/Game/UEDPIE_0_Stage.Stage:Wind_0")
        ue = SimpleNamespace(
            DynamicWindParameters=Values, Vector=lambda *v: v, DynamicWindSubsystem=None,
            ObjectIterator=lambda _: [stage, copy])
        foliage.set_wind(ue, thing("/Game/UEDPIE_0_Stage.Stage"), (-1, 0, 0), 4.5)
        self.assertEqual((len(stage.seen), copy.seen[0]["wind_speed"]), (0, 4.5))
        with self.assertRaises(RuntimeError):
            foliage.set_wind(ue, thing("/Game/Other.Other"), (-1, 0, 0), 4.5)


if __name__ == "__main__":
    unittest.main()
