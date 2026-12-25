"""Offline checks for the private staging worker. Never contact a registry."""

import hashlib
import io
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from urllib.error import HTTPError

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "examples/unreal-studio"))
import stage_image as worker


def descriptor(data):
    return {"size": len(data), "digest": "sha256:" + hashlib.sha256(data).hexdigest()}


class Staging(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name) / "cache"
        self.index = self.folder / "manifest.json"
        self.raw = json.dumps(
            {"config": descriptor(b"config"), "layers": [descriptor(b"layer")]}
        ).encode()
        self.pin = hashlib.sha256(self.raw).hexdigest()
        for name, value in (
            ("PIN", self.pin),
            ("authorize", lambda *_: "test"),
            ("report", lambda **_: None),
        ):
            replacement = patch.object(worker, name, value)
            replacement.start()
            self.addCleanup(replacement.stop)

    def test_short_read_resumes_from_verified_offset(self):
        tail = io.BytesIO(b"er")
        tail.status = 206
        tail.headers = {"Content-Range": "bytes 3-4/5"}
        with (
            patch.object(worker.time, "sleep"),
            patch.object(
                worker,
                "fetch",
                side_effect=[
                    io.BytesIO(self.raw),
                    io.BytesIO(b"config"),
                    io.BytesIO(b"lay"),
                    tail,
                ],
            ) as fetch,
        ):
            worker.stage(self.folder, "", "")
            self.assertEqual(fetch.call_args.args[-1], 3)
        self.assertEqual(self.index.read_bytes(), self.raw)

    def test_bad_range_never_appends(self):
        part = self.folder.parent / "part"
        part.write_bytes(b"lay")
        tail = io.BytesIO(b"er")
        tail.status = 206
        tail.headers = {"Content-Range": "bytes 2-3/5"}
        with self.assertRaises(ValueError):
            worker.receive(tail, part, 5, 3)
        self.assertEqual(part.read_bytes(), b"lay")

    def test_interruption_then_resume(self):
        with (
            patch.object(
                worker,
                "fetch",
                side_effect=[
                    io.BytesIO(self.raw),
                    io.BytesIO(b"config"),
                    io.BytesIO(b"wrong"),
                ],
            ),
            self.assertRaises(ValueError),
        ):
            worker.stage(self.folder, "", "")
        self.assertFalse(self.index.exists())
        with patch.object(
            worker, "fetch", side_effect=[io.BytesIO(self.raw), io.BytesIO(b"layer")]
        ) as fetch:
            worker.stage(self.folder, "", "")
            self.assertEqual(fetch.call_count, 2)
        self.assertEqual(self.index.read_bytes(), self.raw)

    def test_retry_largest_first_preserves_manifest_order(self):
        raw = json.dumps(
            {"config": descriptor(b"config"), "layers": [descriptor(b"large layer")]}
        ).encode()
        with (
            patch.object(worker, "PIN", hashlib.sha256(raw).hexdigest()),
            patch.object(
                worker,
                "fetch",
                side_effect=[
                    io.BytesIO(raw),
                    io.BytesIO(b"large layer"),
                    io.BytesIO(b"config"),
                ],
            ) as fetch,
        ):
            worker.stage(self.folder, "", "", largest_first=True)
            self.assertTrue(
                fetch.call_args_list[1]
                .args[0]
                .endswith(descriptor(b"large layer")["digest"])
            )
        self.assertEqual(self.index.read_bytes(), raw)

    def test_corrupt_cached_blob_is_not_replaced(self):
        self.folder.mkdir()
        bad = self.folder / hashlib.sha256(b"config").hexdigest()
        bad.write_bytes(b"damage")
        with (
            patch.object(worker, "fetch", return_value=io.BytesIO(self.raw)),
            self.assertRaises(ValueError),
        ):
            worker.stage(self.folder, "", "")
        self.assertFalse(self.index.exists())
        self.assertEqual(bad.read_bytes(), b"damage")

    def test_throttle_waits_and_retries(self):
        slow = HTTPError(
            "https://example.invalid", 429, "slow", {"Retry-After": "30"}, None
        )
        with (
            patch.object(worker.time, "sleep") as pause,
            patch.object(
                worker,
                "fetch",
                side_effect=[
                    io.BytesIO(self.raw),
                    slow,
                    io.BytesIO(b"config"),
                    io.BytesIO(b"layer"),
                ],
            ),
        ):
            worker.stage(self.folder, "", "")
            pause.assert_called_once_with(30)
        self.assertTrue(self.index.is_file())

    def test_redirect_has_no_authorization(self):
        redirect = worker.Redirect()
        request = redirect.redirect_request(
            None, None, 302, "", {}, "https://example.invalid/blob"
        )
        self.assertFalse(request.has_header("Authorization"))
        with self.assertRaises(ValueError):
            redirect.redirect_request(
                None, None, 302, "", {}, "http://example.invalid/blob"
            )

    def test_failure_does_not_log_credentials(self):
        with (
            patch.dict(os.environ, EPIC_PULL_TOKEN="private-test"),
            patch.object(
                sys, "argv", ["worker", "--mount", "/vault", "--username", "test"]
            ),
            patch.object(Path, "is_mount", return_value=True),
            patch.object(worker, "stage", side_effect=ValueError("private-test")),
            patch.object(worker, "report") as record,
        ):
            self.assertEqual(worker.main(), 1)
            record.assert_called_once_with(error="ValueError", http=None)
            self.assertNotIn("EPIC_PULL_TOKEN", os.environ)


class Materialisation(unittest.TestCase):
    def test_prefetch_preserves_layer_order_and_rejects_bad_hash(self):
        import restore_engine as restore

        with tempfile.TemporaryDirectory() as folder:
            src = Path(folder)
            layers = [descriptor(data) for data in (b"one", b"two")]
            for layer, data in zip(layers, (b"one", b"two")):
                (src / layer["digest"].split(":")[1]).write_bytes(data)
            index = json.dumps({"layers": layers}).encode()
            (src / "manifest.json").write_bytes(index)
            ordered = []

            def extracted(work, local):
                ordered.append(local.read_bytes())
                version = work / "engine/Engine/Build/Build.version"
                version.parent.mkdir(parents=True, exist_ok=True)
                version.write_text(
                    json.dumps(
                        dict(
                            MajorVersion=5,
                            MinorVersion=9,
                            PatchVersion=0,
                            Changelist=42,
                        )
                    )
                )
                exe = work / "engine" / restore.EDITOR
                exe.parent.mkdir(parents=True, exist_ok=True)
                exe.touch(mode=0o755)

            with (
                patch.object(restore, "PIN", hashlib.sha256(index).hexdigest()),
                patch.object(restore, "EDITOR_LAYERS", [2, 3]),
                patch.object(restore, "extract", side_effect=extracted),
                patch.object(restore, "report"),
            ):
                restore.restore(src, src / "valid", prefetch=True)
                self.assertEqual(ordered, [b"one", b"two"])
                (src / layers[0]["digest"].split(":")[1]).write_bytes(b"bad")
                with self.assertRaises(ValueError):
                    restore.restore(src, src / "invalid", prefetch=True)
                self.assertFalse((src / "invalid").exists())
                self.assertEqual(ordered, [b"one", b"two"])

    def test_hash_failure_never_unpacks(self):
        import restore_engine as restore

        with (
            tempfile.TemporaryDirectory() as folder,
            patch.object(restore.subprocess, "run") as run,
        ):
            source = Path(folder)
            blob = descriptor(b"original")
            (source / blob["digest"].split(":")[1]).write_bytes(b"modified")
            with self.assertRaises(ValueError):
                restore.unpack(source, source, blob)
            run.assert_not_called()

    @unittest.skipUnless(sys.platform == "linux", "the worker uses GNU tar")
    def test_only_engine_files_reach_fresh_output(self):
        import tarfile

        import restore_engine as restore

        with tempfile.TemporaryDirectory() as folder:
            source = Path(folder)
            dest = source / "out"
            archive = source / "layer.tgz"
            version = {
                "MajorVersion": 5,
                "MinorVersion": 9,
                "PatchVersion": 0,
                "Changelist": 42,
            }
            with tarfile.open(archive, "w:gz") as layer:
                for path, content in (
                    (
                        "home/ue4/UnrealEngine/Engine/Build/Build.version",
                        json.dumps(version).encode(),
                    ),
                    (
                        "home/ue4/UnrealEngine/Engine/Binaries/Linux/UnrealEditor",
                        b"fixture",
                    ),
                    ("outside.txt", b"ignore"),
                ):
                    item = tarfile.TarInfo(path)
                    item.size = len(content)
                    item.mode = 0o755
                    layer.addfile(item, io.BytesIO(content))
            blob = descriptor(archive.read_bytes())
            archive.rename(source / blob["digest"].split(":")[1])
            index = json.dumps({"layers": [blob]}).encode()
            (source / "manifest.json").write_bytes(index)
            with (
                patch.object(restore, "PIN", hashlib.sha256(index).hexdigest()),
                patch.object(restore, "EDITOR_LAYERS", [2]),
                patch.object(restore, "report"),
            ):
                result = restore.restore(source, dest)
                self.assertEqual(result["build"], 42)
                self.assertFalse(result["launched"])
                self.assertFalse((dest / "outside.txt").exists())
                with self.assertRaises(ValueError):
                    restore.restore(source, dest)
