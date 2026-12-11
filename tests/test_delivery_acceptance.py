import contextlib
import io
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from specjam.approval import enforce_operator_approval
from specjam.cli import main
from specjam.delivery_assurance import collect_links
from specjam.remote_binding import require_remote_binding

GRAPH = Path(__file__).parents[1] / "src/specjam/payload/workspace/graphs/delivery-graph.json"
SPEC = """# FEATURE-1
## Objective
Avoid duplicates
## REQ-001 — Reject duplicates
Kind: functional
Source: STORY-1
Acceptance criteria:
- No duplicate transaction
"""


class DeliveryAcceptanceTests(unittest.TestCase):
    def test_complete_cli_flow_and_changed_evidence(self):
        with tempfile.TemporaryDirectory() as directory, patch.dict(os.environ, {"SPECJAM_TRUSTED_SIGNER": "", "SPECJAM_APPROVAL_COMMIT": ""}):
            root = Path(directory)
            feature = root / ".specjam" / "work" / "feature"
            feature.mkdir(parents=True)
            (feature / "01-context.md").write_text("Context", encoding="utf-8")
            (feature / "02-spec.md").write_text(SPEC, encoding="utf-8")
            def route(stage):
                with contextlib.redirect_stdout(io.StringIO()):
                    return main(["route", "--graph", str(GRAPH), "--stage", stage,
                                 "--feature-dir", str(feature), "--repository-root", str(root)])
            self.assertEqual(route("context"), 0)
            self.assertEqual(route("spec"), 0)
            (root / "code.py").write_text("implementation", encoding="utf-8")
            (feature / "04-build.md").write_text(collect_links(SPEC, {"REQ-001": ["code.py"]}, root), encoding="utf-8")
            self.assertEqual(route("build"), 0)
            report = root / "report.xml"
            report.write_text("<testsuite><testcase name='test'/></testsuite>", encoding="utf-8")
            (feature / "05-validate.md").write_text(collect_links(SPEC, {"REQ-001": ["report.xml"]}, root, validation=True), encoding="utf-8")
            self.assertEqual(route("validate"), 0)
            report.write_text("<testsuite><testcase><failure/></testcase></testsuite>", encoding="utf-8")
            self.assertEqual(route("validate"), 2)

    def test_configured_approval_fails_closed(self):
        with patch.dict(os.environ, {"SPECJAM_TRUSTED_SIGNER": "a"*40, "SPECJAM_APPROVAL_COMMIT": ""}):
            with self.assertRaises(ValueError):
                enforce_operator_approval(Path("."), Path("."))
        with patch.dict(os.environ, {"SPECJAM_TRUSTED_SIGNER": "a"*40, "SPECJAM_APPROVAL_COMMIT": "b"*40}):
            with patch("specjam.approval.verify_approval", return_value={"verified": True}) as verify:
                self.assertEqual(enforce_operator_approval(Path("."), Path(".")), {"verified": True})
                verify.assert_called_once()

    def test_remote_binding_requires_independent_verifier(self):
        metadata = {"repository": "org/repo", "commit": "a"*40, "specification_sha256": "b"*64}
        for verifier in (None, lambda binding: False):
            with self.assertRaises(ValueError):
                require_remote_binding(metadata, verifier)
        self.assertEqual(require_remote_binding(metadata, lambda binding: binding.repository == "org/repo").commit, "a"*40)
