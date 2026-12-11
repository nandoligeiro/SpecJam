import tempfile
import unittest
from pathlib import Path

from specjam.baseline import baseline
from specjam.execution_authorization import authorize_registered_build
from specjam.test_outcomes import verify_junit

SPEC = """# FEATURE-1
## Objective
Avoid duplicates
## REQ-001 — Reject duplicates
Kind: functional
Source: STORY-1
Acceptance criteria:
- No duplicate transaction
"""


class BaselineVerificationTests(unittest.TestCase):
    def test_baseline_required_and_drift_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            feature = root / "feature"
            feature.mkdir()
            (feature / "01-context.md").write_text("Context", encoding="utf-8")
            spec = feature / "02-spec.md"
            spec.write_text(SPEC, encoding="utf-8")
            with self.assertRaises(ValueError):
                baseline(root, feature)
            digest = baseline(root, feature, register=True)
            metadata = {"graph": "delivery", "stage": "build", "feature_dir": "feature",
                        "specification_sha256": digest, "design_required": False}
            self.assertEqual(authorize_registered_build(metadata, root), digest)
            spec.write_text(SPEC.replace("Avoid duplicates", "New objective"), encoding="utf-8")
            with self.assertRaises(ValueError):
                baseline(root, feature, register=True)
            with self.assertRaises(ValueError):
                authorize_registered_build(metadata, root)

    def test_junit_report(self):
        with tempfile.TemporaryDirectory() as directory:
            report = Path(directory) / "report.xml"
            report.write_text('<testsuite><testcase name="a"/></testsuite>', encoding="utf-8")
            self.assertEqual(verify_junit(report)["passed"], 1)
            for raw in ('<testsuite/>', '<testsuite><testcase><failure/></testcase></testsuite>',
                        '<testsuite><testcase><skipped/></testcase></testsuite>',
                        '<!DOCTYPE testsuite><testsuite><testcase/></testsuite>',
                        '<testsuite failures="1"><testcase/></testsuite>'):
                report.write_text(raw, encoding="utf-8")
                with self.subTest(raw=raw), self.assertRaises(ValueError):
                    verify_junit(report)
