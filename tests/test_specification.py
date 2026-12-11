import copy
import unittest

from specjam.specification import specification_digest, validate_spec


def example():
    return {
        "schema_version": 1,
        "feature_id": "FEATURE-1",
        "objective": "Prevent duplicate transactions",
        "requirements": [{
            "id": "REQ-001", "kind": "functional",
            "statement": "Reject duplicate transaction identifiers",
            "source": "STORY-1",
            "acceptance_criteria": ["Repeated identifier produces no second transaction"],
        }],
    }


class SpecificationTests(unittest.TestCase):
    def test_valid_and_canonical_digest(self):
        document = example()
        self.assertEqual(validate_spec(document), [])
        self.assertEqual(specification_digest(document),
                         specification_digest(dict(reversed(list(document.items())))))
        altered = copy.deepcopy(document)
        altered["requirements"][0]["statement"] = "Different behavior"
        self.assertNotEqual(specification_digest(document), specification_digest(altered))

    def test_duplicate_requirement(self):
        document = example()
        document["requirements"].append(copy.deepcopy(document["requirements"][0]))
        self.assertTrue(any("duplicates" in error for error in validate_spec(document)))
        with self.assertRaises(ValueError):
            specification_digest(document)

    def test_missing_criteria_and_source(self):
        document = example()
        document["requirements"][0]["acceptance_criteria"] = []
        del document["requirements"][0]["source"]
        errors = validate_spec(document)
        self.assertTrue(any("acceptance_criteria" in error for error in errors))
        self.assertTrue(any("source" in error for error in errors))

    def test_malformed_inputs(self):
        for document in (None, [], {}, {"schema_version": True, "requirements": [None]}):
            with self.subTest(document=document):
                self.assertTrue(validate_spec(document))
