import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch
from specjam.sessions import SessionManager, SessionRequest, SessionPolicy, SessionStatus


class DurableRuntimeTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        self.harness = Mock()
        self.harness.start.return_value = "external-1"

    def manager(self):
        return SessionManager({"default": self.harness}, repository_root=self.root)

    def request(self, increment="one", read_only=True):
        return SessionRequest("run", increment, "implementation", "Review", "agent", SessionPolicy(read_only=read_only))

    def test_restart_and_duplicate_dispatch(self):
        first = self.manager()
        record = first.plan(self.request())
        running = first.start(record.session_id)
        second = self.manager()
        self.assertEqual(second.get(record.session_id), running)
        with self.assertRaises(ValueError):
            second.start(record.session_id)
        self.harness.start.assert_called_once()

    def test_uncertain_dispatch_requires_reconciliation(self):
        first = self.manager()
        record = first.plan(self.request())
        self.harness.start.side_effect = ConnectionError("lost response")
        with self.assertRaises(ConnectionError):
            first.start(record.session_id)
        second = self.manager()
        self.assertEqual(second.uncertain_dispatches(), (record,))
        with self.assertRaises(ValueError):
            second.start(record.session_id)
        with self.assertRaises(ValueError):
            second.transition(record.session_id, SessionStatus.CANCELLED)
        updated = second.reconcile_dispatch(record.session_id, external_id="verified-id", reason="Operator verified provider identity")
        self.assertEqual(updated.harness_session_id, "verified-id")
        self.assertEqual(updated.status, SessionStatus.RUNNING)
        self.assertEqual(second.uncertain_dispatches(), ())
        self.harness.start.assert_called_once()

    @patch("specjam.execution_authorization.authorize_session")
    def test_single_writer_across_managers(self, _authorization):
        first, second = self.manager(), self.manager()
        one = first.plan(self.request("one", False))
        two = second.plan(self.request("two", False))
        first.start(one.session_id)
        with self.assertRaisesRegex(ValueError, "another writable session"):
            second.start(two.session_id)
        self.harness.start.assert_called_once()
        first.cancel(one.session_id)
        second.start(two.session_id)
        self.assertEqual(self.harness.start.call_count, 2)
