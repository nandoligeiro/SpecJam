import json
import sqlite3
import tempfile
import unittest
from pathlib import Path
from dataclasses import replace

from specjam.audit_ledger import AuditLedger
from specjam.evidence_provenance import capture_evidence, verify_evidence
from specjam.skills import SkillReference, SkillResolver, InMemorySkillProvider, GitSkillProvider


class IntegrityTests(unittest.TestCase):
    def test_chain_checkpoint_and_tampering(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "audit.sqlite3"
            ledger = AuditLedger(path)
            first = ledger.append({"event": "one"})
            second = ledger.append({"event": "two"})
            self.assertEqual(ledger.verify(first), second)
            with sqlite3.connect(path) as db:
                db.execute("DELETE FROM events WHERE seq=2")
            self.assertEqual(ledger.verify(), first)
            with self.assertRaisesRegex(ValueError, "checkpoint"):
                ledger.verify(second)
            with sqlite3.connect(path) as db:
                db.execute("UPDATE events SET payload=?", (json.dumps({"event": "tampered"}),))
            with self.assertRaisesRegex(ValueError, "integrity"):
                ledger.verify()

    def test_evidence_binding_rejects_log_and_request_drift(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            stdout, stderr = root / "stdout", root / "stderr"
            stdout.write_text("passed", encoding="utf-8")
            stderr.write_text("", encoding="utf-8")
            auth = {"request_sha256": "a"*64, "specification_sha256": "b"*64}
            manifest = capture_evidence("execution", auth, stdout, stderr)
            self.assertTrue(verify_evidence(manifest, "execution", auth, stdout, stderr))
            with self.assertRaises(ValueError):
                verify_evidence(manifest, "other", auth, stdout, stderr)
            stdout.write_text("changed", encoding="utf-8")
            with self.assertRaises(ValueError):
                verify_evidence(manifest, "execution", auth, stdout, stderr)

    def test_forged_skill_hash_and_revision_rejected(self):
        class Forged(InMemorySkillProvider):
            def resolve(self, reference, *, revision=None):
                return replace(super().resolve(reference, revision=revision), content="modified")
        resolver = SkillResolver({"test": Forged({("skill", "latest"): "original"})})
        with self.assertRaisesRegex(ValueError, "inconsistent"):
            resolver.resolve((SkillReference.parse("test/skill@latest"),))
        with tempfile.TemporaryDirectory() as directory:
            provider = GitSkillProvider("test", "unused", cache_dir=directory, offline=True)
            with self.assertRaisesRegex(ValueError, "immutable"):
                provider._materialize("../escape")
