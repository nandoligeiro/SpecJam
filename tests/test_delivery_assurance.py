import hashlib
import tempfile
import unittest
from pathlib import Path

from specjam.delivery_assurance import assess_delivery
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


class DeliveryAssuranceTests(unittest.TestCase):
    def test_trace_evidence_and_drift(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "code.py").write_bytes(b"implementation")
            (root / "test.xml").write_bytes(b"test evidence")
            digest = specification_digest(parse_markdown_spec(SPEC))
            code_hash = hashlib.sha256(b"implementation").hexdigest()
            test_hash = hashlib.sha256(b"test evidence").hexdigest()
            build = f"Specification SHA256: {digest}\n## Traceability\n- REQ-001 | code.py | {code_hash}\n"
            validation = f"Specification SHA256: {digest}\n## Verification evidence\n- REQ-001 | test.xml | {test_hash}\n"
            self.assertEqual(assess_delivery(SPEC, build, validation, root)["evidence_linked_requirements"], ["REQ-001"])
            with self.assertRaisesRegex(ValueError, "specification drift"):
                assess_delivery(SPEC.replace("Avoid duplicates", "New objective"), build, validation, root)
            with self.assertRaises(ValueError):
                assess_delivery(SPEC, build.replace("REQ-001", "REQ-999"), validation, root)
            with self.assertRaises(ValueError):
                assess_delivery(SPEC, build.replace("code.py", "../code.py"), validation, root)
            (root / "test.xml").write_bytes(b"changed")
            with self.assertRaisesRegex(ValueError, "validation evidence drift"):
                assess_delivery(SPEC, build, validation, root)
            (root / "code.py").write_bytes(b"changed")
            with self.assertRaisesRegex(ValueError, "implementation evidence drift"):
                assess_delivery(SPEC, build, None, root)
