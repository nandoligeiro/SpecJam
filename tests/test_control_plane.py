import tempfile
import unittest
from dataclasses import replace
from pathlib import Path
from unittest.mock import patch

from specjam.approval import enforce_operator_approval
from specjam.baseline import baseline
from specjam.execution_authorization import authorize_session
from specjam.sessions import SessionManager, SessionPolicy, SessionRequest


class ControlPlaneTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        feature = self.root / "feature"
        feature.mkdir()
        (feature / "01-context.md").write_text("Context", encoding="utf-8")
        (feature / "02-spec.md").write_text(
            "# FEATURE-1\n## Objective\nAvoid duplicates\n## REQ-001 — Reject duplicates\n"
            "Kind: functional\nSource: Context\nAcceptance criteria:\n- No duplicates\n",
            encoding="utf-8")
        self.feature = feature
        self.digest = baseline(self.root, feature, register=True)
        self.request = SessionRequest("run", "inc", "implementation", "Fix duplicates",
            "implementation-agent", SessionPolicy(), metadata={
                "graph": "delivery", "stage": "build", "feature_dir": "feature",
                "specification_sha256": self.digest, "design_required": False})

    def test_missing_or_forged_identity_rejected(self):
        for metadata in ({}, {"graph": "delivery"}, {"graph": "other", "stage": "build"},
                         {**self.request.metadata, "stage": "context"},
                         {**self.request.metadata, "specification_sha256": "bad"}):
            with self.subTest(metadata=metadata), self.assertRaises(ValueError):
                authorize_session(replace(self.request, metadata=metadata), self.root)

    def test_required_signature_cannot_be_omitted(self):
        with patch.dict("os.environ", {"SPECJAM_TRUSTED_SIGNER": "", "SPECJAM_APPROVAL_COMMIT": ""}):
            with self.assertRaisesRegex(ValueError, "signed approval required"):
                authorize_session(self.request, self.root)

    def test_request_binding_and_drift(self):
        with patch("specjam.approval.enforce_operator_approval", return_value={"verified": True}):
            first = authorize_session(self.request, self.root)
            second = authorize_session(replace(self.request, objective="Other objective"), self.root)
            self.assertNotEqual(first["request_sha256"], second["request_sha256"])
            self.assertEqual(first["specification_sha256"], self.digest)
            self.assertEqual(first["approval"], {"verified": True})
            (self.feature / "02-spec.md").write_text("invalid", encoding="utf-8")
            with self.assertRaises(ValueError):
                authorize_session(self.request, self.root)

    def test_read_only_and_reviewer_policy(self):
        advisory = replace(self.request, metadata={}, policy=SessionPolicy(read_only=True))
        self.assertTrue(authorize_session(advisory, self.root)["read_only"])
        reviewer = replace(advisory, role="review:domain", agent="wrong",
                           metadata={"graph": "delivery", "stage": "spec"})
        with self.assertRaisesRegex(ValueError, "reviewer"):
            authorize_session(reviewer, self.root)
        with self.assertRaises(ValueError):
            SessionPolicy.from_dict({"read_only": "false"})

    def test_manager_blocks_before_provider_dispatch(self):
        from unittest.mock import Mock
        harness = Mock()
        manager = SessionManager({"default": harness}, repository_root=self.root)
        planned = manager.plan(replace(self.request, metadata={}))
        with self.assertRaises(ValueError):
            manager.start(planned.session_id)
        harness.start.assert_not_called()
