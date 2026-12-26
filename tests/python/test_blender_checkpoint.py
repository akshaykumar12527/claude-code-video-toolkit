"""Run a private receiver process per call, replacing only the SSH connection."""

import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

import test_blender_market as market
from blender_checkpoint import delivery, encode

RECEIVER = Path(__file__).resolve().parents[2] / "tools/blender_checkpoint.py"
SCOPE = "1" * 32


class DeliveryTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.scope = self.root / "scope"
        self.scope.write_text(f"vast {SCOPE}\n")
        self.send = delivery("fixture", "vast", SCOPE)
        self.intent = dict(format="marketplace-v1", worker="studio-" + "0" * 16,
                           binding="a" * 64, provider="vast", deadline_us=42, held_micro_usd=1)
        self.receipt = dict(self.intent, receipt="42")
        run = subprocess.run

        def local(command, **kwargs):
            self.assertEqual(command[-2:], ["fixture", "toolkit-checkpoint"])
            self.assertIn("-oStrictHostKeyChecking=yes", command)
            self.assertLess(kwargs["timeout"], 10)
            return run([sys.executable, "-ESB", str(RECEIVER)], cwd=self.root, **kwargs)

        mock = patch("blender_checkpoint.subprocess.run", side_effect=local)
        self.connection = mock.start()
        self.addCleanup(mock.stop)

    def exercise(self, provider):
        self.scope.write_text(f"{provider} {SCOPE}\n")
        case = market.MarketplaceTests("test_" + provider)
        self.addCleanup(case.doCleanups)
        case.setUp()
        result = case.execute(getattr(case, provider), checkpoint=delivery("fixture", provider, SCOPE))
        self.assertEqual(result["state"], "COMPLETED")
        case.doCleanups()
        self.assertEqual(self.connection.call_count, 2)
        intent, receipt = [(self.root / (name + ".record")).read_bytes().split(b"\n")
                           for name in ("intent", "receipt")]
        self.assertEqual(receipt[0], f"{provider} {SCOPE} receipt".encode())
        self.assertEqual(json.loads(receipt[1]), dict(json.loads(intent[1]),
                         receipt="42" if provider == "vast" else "receipt"))

    def test_vast(self):
        self.exercise("vast")

    def test_salad(self):
        self.exercise("salad")

    def test_scope_and_order(self):
        with self.assertRaises(subprocess.CalledProcessError):
            self.send("receipt", encode(self.receipt))
        other = delivery("fixture", "vast", "2" * 32)
        with self.assertRaises(subprocess.CalledProcessError):
            other("intent", encode(self.intent))
        self.assertFalse((self.root / "intent.record").exists())
        self.send("intent", encode(self.intent))
        self.scope.write_text("vast " + "2" * 32 + "\n")
        with self.assertRaises(subprocess.CalledProcessError):
            other("receipt", encode(self.receipt))
        self.assertFalse((self.root / "receipt.record").exists())

    def test_replay_and_conflict(self):
        for phase, data in [("intent", self.intent), ("receipt", self.receipt)]:
            reply = self.send(phase, encode(data))
            self.assertEqual(reply, self.send(phase, encode(data)))
            with self.assertRaises(subprocess.CalledProcessError):
                self.send(phase, encode(dict(data, held_micro_usd=2)))
        with self.assertRaises(subprocess.CalledProcessError):
            self.send("receipt", encode(dict(self.receipt, receipt="43")))
        with self.assertRaises(subprocess.CalledProcessError):
            self.send("intent", encode(self.intent))

    def test_refuse_before_transport(self):
        with self.assertRaises(ValueError):
            delivery("-option", "vast", SCOPE)
        for changes in (dict(provider="salad"), dict(secret="test"), dict(format="simulation-v1"),
                        dict(held_micro_usd=True), dict(binding="bad")):
            with self.assertRaises(ValueError):
                self.send("intent", encode(dict(self.intent, **changes)))
        self.connection.assert_not_called()

    def test_lost_reply(self):
        local = self.connection.side_effect

        def lost(*args, **kwargs):
            result = local(*args, **kwargs)
            result.stdout = b"unrelated\n"
            return result

        self.connection.side_effect = lost
        with self.assertRaises(ValueError):
            self.send("intent", encode(self.intent))
        self.assertTrue((self.root / "intent.record").exists())

    def test_restricted_command(self):
        import shutil

        for name in ("blender_checkpoint", "blender_checkpoint_receiver", "blender_intent_reader"):
            shutil.copyfile(RECEIVER.with_name(name + ".py"), self.root / (name + ".py"))
        slot = self.root / "vast"
        slot.mkdir(mode=0o700)
        scope = slot / "scope"
        body = f"vast {SCOPE} intent\n".encode() + encode(self.intent)

        def invoke(command="toolkit-checkpoint"):
            return subprocess.Popen(
                [sys.executable, "-ISB", str(self.root / "blender_checkpoint_receiver.py"), "vast"],
                stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                env={"SSH_ORIGINAL_COMMAND": command},
            )

        def refused(command="toolkit-checkpoint"):
            with invoke(command) as process:
                self.assertEqual(process.communicate(body, timeout=5), (b"", b"Recovery checkpoint refused\n"))
                self.assertNotEqual(process.returncode, 0)
                self.assertFalse((slot / "intent.record").exists())

        refused()
        scope.write_text(f"salad {SCOPE}\n")
        refused()
        scope.write_text(self.scope.read_text())
        refused("toolkit-checkpoint extra")
        refused("")
        slot.chmod(0o755)
        refused()
        slot.chmod(0o700)
        with invoke() as process:
            from hashlib import sha256
            self.assertEqual(process.communicate(body, timeout=5),
                             (sha256(body).hexdigest().encode() + b"\n", b""))
            self.assertEqual(process.returncode, 0)
            self.assertEqual((slot / "intent.record").read_bytes(), body)

    def test_explicit_ssh_profile(self):
        delivery("fixture", "vast", SCOPE, profile=self.scope)("intent", encode(self.intent))
        self.assertEqual(self.connection.call_args.args[0][:3], ["ssh", "-F", str(self.scope.resolve())])
