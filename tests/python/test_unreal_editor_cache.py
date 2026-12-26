"""Synthetic mounts only. No engine, provider or private assets."""

import hashlib
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "examples/unreal-studio"))
import cache_editor as editor


class EditorCache(unittest.TestCase):
    def setUp(self):
        root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.source, self.target = root / "source", root / "target"
        self.source.mkdir()
        self.target.mkdir()
        layers = []
        self.names = []
        for n in range(2, 32):
            data = str(n).encode()
            sha = hashlib.sha256(data).hexdigest()
            layers.append(dict(size=len(data), digest="sha256:" + sha))
            if 17 <= n <= 24:
                (self.source / sha).write_bytes(data)
                self.names.append(sha)
        self.raw = json.dumps(dict(layers=layers)).encode()
        (self.source / "manifest.json").write_bytes(self.raw)
        self.enterContext(patch.object(editor, "PIN", hashlib.sha256(self.raw).hexdigest()))

    def test_preview_copy_and_warm_hit(self):
        plan = editor.cache(self.source, self.target)
        self.assertEqual(plan["missing_bytes"], len(self.raw) + 16)
        self.assertEqual(list(self.target.iterdir()), [])
        result = editor.cache(self.source, self.target, copy=True)
        self.assertEqual(result["copied_bytes"], plan["missing_bytes"])
        self.assertEqual({p.name for p in self.target.iterdir()}, {*self.names, "manifest.json"})
        with patch.object(editor, "transfer") as transfer:
            warm = editor.cache(self.source, self.target, copy=True)
            self.assertTrue(warm["ready"])
            self.assertEqual(warm["missing_bytes"], 0)
            transfer.assert_not_called()

    def test_failed_transfer_reuses_only_verified_layers(self):
        last = self.source / self.names[-1]
        last.write_bytes(b"xx")
        with self.assertRaises(ValueError):
            editor.cache(self.source, self.target, copy=True)
        self.assertFalse((self.target / "manifest.json").exists())
        last.write_bytes(b"24")
        result = editor.cache(self.source, self.target, copy=True)
        self.assertEqual(result["copied_bytes"], len(self.raw) + 2)

    def test_refuse_corrupt_linked_or_incomplete_cache(self):
        editor.cache(self.source, self.target, copy=True)
        blob = self.target / self.names[0]
        blob.write_bytes(b"xx")
        with self.assertRaises(ValueError):
            editor.cache(self.source, self.target, copy=True)
        blob.unlink()
        with self.assertRaises(ValueError):
            editor.cache(self.source, self.target, copy=True)
        blob.symlink_to(self.source / blob.name)
        with self.assertRaises(ValueError):
            editor.cache(self.source, self.target, copy=True)

    def test_abandoned_copy_blocks_retry_without_deleting_it(self):
        stale = self.target / ".editor-copy-old"
        stale.mkdir()
        (stale / "part").write_bytes(b"partial")
        with self.assertRaisesRegex(ValueError, "abandoned"):
            editor.cache(self.source, self.target, copy=True)
        self.assertEqual((stale / "part").read_bytes(), b"partial")
        self.assertEqual(list(self.target.iterdir()), [stale])

    def test_refuse_wrong_manifest(self):
        (self.source / "manifest.json").write_bytes(b"{}")
        with self.assertRaises(ValueError):
            editor.cache(self.source, self.target, copy=True)
        self.assertEqual(list(self.target.iterdir()), [])


class ContractWindow(unittest.TestCase):
    def test_expired_unverified_and_long_offers_do_not_count(self):
        from vast_window import screen

        def offer(seconds, tier=1):
            return dict(verification="verified", hosting_type=tier, end_date=10000 + seconds)

        rows = [offer(t) for t in (-1, 0, 899, 900, 3600, 3601, float("nan"))]
        rows.extend([offer(1800, 0), {}, dict(offer(1800), verification="unverified")])
        result = screen(rows, 10000)
        self.assertEqual(result["ignored"], 4)
        self.assertEqual(result["expired"], 2)
        self.assertEqual(result["within_window"], 2)
        self.assertFalse(result["provisioning_enabled"])
