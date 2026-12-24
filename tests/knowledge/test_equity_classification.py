"""Tests for conservative SIC-based valuation-family classification."""

import unittest

from quantmind.knowledge.equity_classification import (
    classify_equity_from_sic,
)


class EquityClassificationTests(unittest.TestCase):
    def test_bank_receives_bank_specific_methods(self):
        result = classify_equity_from_sic("6021", "Example Bank")
        self.assertEqual(result.archetype, "bank")
        self.assertIn("bank_residual_income", result.candidate_valuation_methods)
        self.assertNotIn("greenwald_epv", result.candidate_valuation_methods)
        self.assertTrue(result.human_review_required)

    def test_insurer_receives_insurance_specific_methods(self):
        result = classify_equity_from_sic("6311", "Example Insurer")
        self.assertEqual(result.archetype, "insurer")
        self.assertIn(
            "insurance_embedded_value", result.candidate_valuation_methods
        )
        self.assertIn("residual_income", result.candidate_valuation_methods)

    def test_reit_is_a_candidate_not_an_assumed_status(self):
        result = classify_equity_from_sic(6798, "Example Property Trust")
        self.assertEqual(result.archetype, "reit_candidate")
        self.assertIn("reit_nav_ffo", result.candidate_valuation_methods)
        self.assertTrue(any("confirm REIT status" in item for item in [result.rationale]))

    def test_beverage_company_gets_greenwald_candidate(self):
        result = classify_equity_from_sic(
            "2080", "Example Beverage Co", sic_description="Beverages"
        )
        self.assertEqual(result.archetype, "consumer_staples")
        self.assertIn("greenwald_epv", result.candidate_valuation_methods)
        self.assertEqual(result.confidence, "medium")

    def test_pharma_uses_pipeline_aware_methods(self):
        result = classify_equity_from_sic("2834", "Example Pharma")
        self.assertEqual(result.archetype, "pharmaceutical")
        self.assertIn("rnpv", result.candidate_valuation_methods)
        self.assertNotIn("greenwald_epv", result.candidate_valuation_methods)

    def test_unknown_sic_does_not_default_to_generic_dcf(self):
        result = classify_equity_from_sic("9999", "Unclassified Issuer")
        self.assertEqual(result.archetype, "unknown")
        self.assertEqual(
            result.candidate_valuation_methods, ["manual_method_selection"]
        )
        self.assertEqual(result.confidence, "low")

    def test_broad_real_estate_code_requires_more_specific_review(self):
        result = classify_equity_from_sic("6512", "Example Property Co")
        self.assertEqual(result.archetype, "real_estate")
        self.assertNotEqual(result.archetype, "reit_candidate")

    def test_invalid_sic_and_blank_issuer_are_rejected(self):
        with self.assertRaisesRegex(ValueError, "one to four digits"):
            classify_equity_from_sic("20A0", "Example Co")
        with self.assertRaisesRegex(ValueError, "must not be blank"):
            classify_equity_from_sic("2080", "  ")


if __name__ == "__main__":
    unittest.main()
