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


    def test_small_documentation_delivery_and_complex_design_use_same_gate(self):
        import subprocess
        from specjam.installer import install, scaffold_flow
        from specjam.classification import classify_request
        with tempfile.TemporaryDirectory() as directory, patch.dict(os.environ, {"SPECJAM_TRUSTED_SIGNER": "", "SPECJAM_APPROVAL_COMMIT": ""}):
            root = Path(directory)
            def git(*args):
                return subprocess.check_output(["git", "-C", directory, *args]).decode().strip()
            git("init")
            git("config", "user.name", "Test")
            git("config", "user.email", "test@example.invalid")
            git("config", "commit.gpgsign", "false")
            install(root)
            (root / "README.md").write_text("Old", encoding="utf-8")
            git("add", ".")
            git("commit", "-m", "initial")
            feature = scaffold_flow(root, "delivery", "small")
            self.assertEqual(classify_request("Fix README typo").flow, "delivery")
            self.assertEqual(len(list(feature.glob("*.md"))), 4)
            (feature / "01-context.md").write_text("Fix the documentation", encoding="utf-8")
            (feature / "02-spec.md").write_text(SPEC, encoding="utf-8")
            def route(stage, feature, *flags):
                with contextlib.redirect_stdout(io.StringIO()):
                    return main(["route", "--graph", str(GRAPH), "--stage", stage,
                                 "--feature-dir", str(feature), "--repository-root", str(root), *flags])
            self.assertEqual(route("context", feature), 0)
            self.assertEqual(route("spec", feature), 0)
            (root / "README.md").write_text("Corrected documentation", encoding="utf-8")
            (feature / "04-build.md").write_text(collect_links(SPEC, {"REQ-001": ["README.md"]}, root), encoding="utf-8")
            (feature / "05-validate.md").write_text(collect_links(SPEC, {"REQ-001": ["README.md"]}, root, validation=True), encoding="utf-8")
            self.assertEqual(route("build", feature), 0)
            self.assertEqual(route("validate", feature), 0)
            (root / "unexpected.py").write_text("code", encoding="utf-8")
            self.assertEqual(route("validate", feature), 2)
            complex_feature = scaffold_flow(root, "delivery", "complex", design_required=True)
            self.assertEqual(len(list(complex_feature.glob("*.md"))), 5)
            self.assertEqual(classify_request("Migrate payment architecture").flow, "discovery")
            (complex_feature / "01-context.md").write_text("Complex context", encoding="utf-8")
            (complex_feature / "02-spec.md").write_text(SPEC.replace("FEATURE-1", "FEATURE-2"), encoding="utf-8")
            self.assertEqual(route("context", complex_feature), 0)
            self.assertEqual(route("spec", complex_feature, "--flag", "design_required=true"), 0)
            (complex_feature / "03-design.md").unlink()
            self.assertEqual(route("design", complex_feature), 2)
            scaffold_flow(root, "delivery", "complex", design_required=True)
            (complex_feature / "03-design.md").write_text("Design decision", encoding="utf-8")
            self.assertEqual(route("design", complex_feature), 0)
