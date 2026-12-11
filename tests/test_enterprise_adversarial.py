import tempfile
import unittest
from pathlib import Path

from specjam.delivery_assurance import assess_delivery, collect_links
from specjam.execution_authorization import authorize_delivery_build
from specjam.specification import parse_markdown_spec, specification_digest

SPEC = """# FEATURE-1
## Objective
Avoid duplicates
## REQ-001 — Reject duplicates
Kind: functional
Source: STORY-1
Acceptance criteria:
- No duplicate transaction
"""


class EnterpriseAdversarialTests(unittest.TestCase):
    def test_execution_preflight(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            feature = root / "feature"
            feature.mkdir()
            (feature / "01-context.md").write_text("Context", encoding="utf-8")
            (feature / "02-spec.md").write_text(SPEC, encoding="utf-8")
            digest = specification_digest(parse_markdown_spec(SPEC))
            metadata = {"graph": "delivery", "stage": "build", "feature_dir": "feature",
                        "specification_sha256": digest, "design_required": False}
            self.assertEqual(authorize_delivery_build(metadata, root), digest)
            for patch in ({"feature_dir": ".."}, {"specification_sha256": "fake"},
                          {"design_required": True}, {"design_required": "false"}):
                with self.subTest(patch=patch), self.assertRaises(ValueError):
                    authorize_delivery_build({**metadata, **patch}, root)
            (feature / "02-spec.md").write_text(SPEC.replace("Avoid duplicates", "Changed"), encoding="utf-8")
            with self.assertRaises(ValueError):
                authorize_delivery_build(metadata, root)

    def test_evidence_round_trip_and_tampering(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            (root / "code.py").write_text("code", encoding="utf-8")
            (root / "test.xml").write_text("report", encoding="utf-8")
            build = collect_links(SPEC, {"REQ-001": ["code.py"]}, root)
            validate = collect_links(SPEC, {"REQ-001": ["test.xml"]}, root, validation=True)
            self.assertEqual(assess_delivery(SPEC, build, validate, root)["evidence_linked_requirements"], ["REQ-001"])
            for links in ({}, {"REQ-001": ["../outside"]}, {"REQ-001": ["missing"]},
                          {"REQ-999": ["code.py"]}, {"REQ-001": ["code.py\nforged"]}):
                with self.subTest(links=links), self.assertRaises(ValueError):
                    collect_links(SPEC, links, root)
            (root / "test.xml").write_text("tampered", encoding="utf-8")
            with self.assertRaises(ValueError):
                assess_delivery(SPEC, build, validate, root)
