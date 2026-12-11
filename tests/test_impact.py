import unittest

from specjam.impact import analyze_impact

SPEC = """# FEATURE-1
## Objective
Avoid duplicates
## REQ-001 — Reject duplicates
Kind: functional
Source: STORY-1
Acceptance criteria:
- No duplicate transaction
"""


class ImpactTests(unittest.TestCase):
    def test_unchanged(self):
        result = analyze_impact(SPEC, SPEC)
        self.assertEqual(result["changed"], [])
        self.assertEqual(result["revalidate"], [])
        self.assertFalse(result["review_required"])

    def test_changed_criteria(self):
        result = analyze_impact(SPEC, SPEC.replace("No duplicate transaction", "No duplicate event"))
        self.assertEqual(result["changed"], ["REQ-001"])
        self.assertEqual(result["revalidate"], ["REQ-001"])
        self.assertTrue(result["review_required"])

    def test_added_and_removed(self):
        replacement = SPEC.replace("REQ-001", "REQ-002")
        result = analyze_impact(SPEC, replacement)
        self.assertEqual(result["added"], ["REQ-002"])
        self.assertEqual(result["removed"], ["REQ-001"])
        self.assertTrue(result["review_required"])

    def test_objective_change_and_identity(self):
        self.assertEqual(analyze_impact(SPEC, SPEC.replace("Avoid duplicates", "Reduce costs"))["revalidate"], ["REQ-001"])
        with self.assertRaises(ValueError):
            analyze_impact(SPEC, SPEC.replace("FEATURE-1", "FEATURE-2"))
