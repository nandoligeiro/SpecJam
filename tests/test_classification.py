import unittest

from specjam.classification import classify_request


class ClassificationTests(unittest.TestCase):
    def test_ambiguous_or_critical_work_starts_in_discovery(self):
        self.assertEqual(classify_request("Change the payment architecture", critical=True).flow, "discovery")
        self.assertEqual(classify_request("",).flow, "discovery")

    def test_bounded_work_stays_in_daily(self):
        self.assertEqual(classify_request("What is the current API?").flow, "daily")


    def test_changes_never_use_daily(self):
        for request in ("Fix a README typo", "Can you update the documentation?", "Corrigir documentação", "Crie um endpoint?", "Update API?"):
            with self.subTest(request=request):
                self.assertEqual(classify_request(request).flow, "delivery")
        self.assertEqual(classify_request("Fix a README typo").level, "L1")
        self.assertEqual(classify_request("Small security fix").flow, "discovery")
        self.assertEqual(classify_request("Corrigir pagamento").flow, "discovery")
        self.assertEqual(classify_request("Como funciona o cache?").flow, "daily")


if __name__ == "__main__":
    unittest.main()
