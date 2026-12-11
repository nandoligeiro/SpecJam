import tempfile
import unittest
from pathlib import Path

from specjam.baseline import baseline, revise_baseline
from specjam.delivery_assurance import assess_delivery, collect_links
from specjam.sessions import SessionManager, SessionPolicy, SessionRequest

SPEC = """# FEATURE-1
## Objective
Avoid duplicates
## REQ-001 — Reject duplicates
Kind: functional
Source: STORY-1
Acceptance criteria:
- No duplicate transaction
"""


class ControlledEvolutionTests(unittest.TestCase):
    def test_revision_and_stale_compare_and_swap(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            feature = root / "feature"
            feature.mkdir()
            spec = feature / "02-spec.md"
            spec.write_text(SPEC, encoding="utf-8")
            old = baseline(root, feature, register=True)
            spec.write_text(SPEC.replace("Avoid duplicates", "Avoid repeated events"), encoding="utf-8")
            new = revise_baseline(root, feature, old, "Clarify objective")["specification_sha256"]
            self.assertNotEqual(old, new)
            self.assertEqual(baseline(root, feature), new)
            with self.assertRaises(ValueError):
                revise_baseline(root, feature, old, "Stale revision")

    def test_mandatory_test_outcomes(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            (root / "code.py").write_text("code", encoding="utf-8")
            report = root / "report.xml"
            report.write_text("<testsuite><testcase/></testsuite>", encoding="utf-8")
            build = collect_links(SPEC, {"REQ-001": ["code.py"]}, root)
            validation = collect_links(SPEC, {"REQ-001": ["report.xml"]}, root, validation=True)
            assess_delivery(SPEC, build, validation, root, require_test_outcomes=True)
            report.write_text("<testsuite><testcase><failure/></testcase></testsuite>", encoding="utf-8")
            validation = collect_links(SPEC, {"REQ-001": ["report.xml"]}, root, validation=True)
            with self.assertRaises(ValueError):
                assess_delivery(SPEC, build, validation, root, require_test_outcomes=True)

    def test_session_dispatch_rejects_missing_baseline(self):
        class Harness:
            def start(self, request):
                raise AssertionError("must not dispatch")

        with tempfile.TemporaryDirectory() as temp:
            manager = SessionManager({"default": Harness()}, repository_root=temp)
            session = manager.plan(SessionRequest("r", "i", "implementation", "Build", "agent",
                SessionPolicy(), metadata={"graph": "delivery", "stage": "build"}))
            with self.assertRaises(ValueError):
                manager.start(session.session_id)
