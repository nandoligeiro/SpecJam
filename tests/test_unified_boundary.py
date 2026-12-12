import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from specjam.session_repository import SessionRepository
from specjam.sessions import SessionRequest, SessionPolicy
from specjam.execution import CommandExecutionHarness, CommandProfile
from specjam.artifact_writer import apply
from specjam.installer import install, scaffold_flow


class UnifiedBoundaryTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.repo = SessionRepository(self.root / ".specjam/state/sessions.sqlite3")
        self.request = SessionRequest("run", "inc", "implementation", "Change", "agent", SessionPolicy())

    def test_external_and_managed_exclusion(self):
        record = self.repo.create(self.request)
        self.repo.acquire_writer("artifact", "one")
        with self.assertRaises(ValueError):
            self.repo.reserve(record)
        self.repo.release_writer("one")
        self.repo.reserve(record)
        with self.assertRaises(ValueError):
            self.repo.acquire_writer("execution", "two")
        self.repo.verify_managed_reservation(record.session_id, self.request)
        with self.assertRaisesRegex(ValueError, "already consumed"):
            self.repo.verify_managed_reservation(record.session_id, self.request)

    def test_direct_dispatch_denied_before_spawn(self):
        record = self.repo.create(self.request)
        self.repo.reserve(record)
        harness = CommandExecutionHarness(CommandProfile.codex(), workdir=self.root)
        with patch("specjam.execution_authorization.authorize_session", return_value={}), patch("specjam.execution.subprocess.Popen") as spawn:
            with self.assertRaisesRegex(ValueError, "another writable operation"):
                harness.start(self.request)
            spawn.assert_not_called()

    def test_artifact_write_conflicts_with_execution(self):
        install(self.root)
        work = scaffold_flow(self.root, "delivery", "feature")
        path = work / "01-context.md"
        before = path.read_bytes()
        self.repo.acquire_writer("execution", "active")
        with self.assertRaisesRegex(ValueError, "another writable operation"):
            apply(self.root, "feature", "delivery", "context", path.name, "# Context\\nNew body", expected_sha256="x", proposed_sha256="y")
        self.assertEqual(path.read_bytes(), before)
