"""Tests for conservative SIC-based valuation-family classification."""

import datetime
import unittest

from quantmind.knowledge._base import SourceRef
from quantmind.knowledge.greenwald import GreenwaldAnalystAssumption
from quantmind.knowledge.greenwald_segment_mix import (\n    build_greenwald_segment_mix_analysis,\n)

from quantmind.knowledge.equity_classification import (
    classify_equity_from_sic,
)


class EquityClassificationTests(unittest.TestCase):
    def test_bank_receives_bank_specific_methods(self):
        result = classify_equity_from_sic("6021", "Example Bank")
        self.assertEqual(result.archetype, "bank")
        self.assertIn(
            "bank_residual_income", result.candidate_valuation_methods
        )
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
        self.assertTrue("confirm REIT status" in result.rationale)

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


    def test_segment_mix_is_attached_as_context_without_overriding_sic_archetype(\n        self,\n    ):
        as_of = datetime.datetime(2026, 12, 24, tzinfo=datetime.timezone.utc)
        mix = build_greenwald_segment_mix_analysis(
            as_of=as_of,
            segment_revenue_shares=(
                GreenwaldAnalystAssumption(
                    name="Beverages",
                    value="0.7",
                    unit="ratio",
                    rationale="Reported segment share supplied for review.",
                    as_of=as_of,
                    source=SourceRef(
                        kind="manual",
                        uri="research://segments/beverages",
                    ),
                ),
                GreenwaldAnalystAssumption(
                    name="Other",
                    value="0.3",
                    unit="ratio",
                    rationale="Reported segment share supplied for review.",
                    as_of=as_of,
                    source=SourceRef(
                        kind="manual",
                        uri="research://segments/other",
                    ),
                ),
            ),
            revenue_coverage_confirmed=True,
        )

        result = classify_equity_from_sic(
            "2080",
            "Example Beverage Co",
            segment_mix_analysis=mix,
        )

        self.assertEqual(result.archetype, "consumer_staples")
        self.assertIn("greenwald_epv", result.candidate_valuation_methods)
        self.assertEqual(result.classification_basis, "sic_code_only")
        self.assertIs(result.segment_mix_analysis, mix)
        self.assertEqual(
            result.segment_mix_analysis.concentration_status,
            "complete",
        )
        self.assertTrue(result.human_review_required)

    def test_incomplete_segment_mix_stays_incomplete_in_classification_context(\n        self,\n    ):
        as_of = datetime.datetime(2026, 12, 24, tzinfo=datetime.timezone.utc)
        mix = build_greenwald_segment_mix_analysis(
            as_of=as_of,
            segment_revenue_shares=(
                GreenwaldAnalystAssumption(
                    name="Beverages",
                    value="0.7",
                    unit="ratio",
                    rationale="Disclosed segment share; remaining coverage unknown.",
                    as_of=as_of,
                    source=SourceRef(
                        kind="manual",
                        uri="research://segments/beverages",
                    ),
                ),
            ),
            revenue_coverage_confirmed=False,
        )

        result = classify_equity_from_sic(
            "2080",
            "Example Beverage Co",
            segment_mix_analysis=mix,
        )

        self.assertEqual(result.archetype, "consumer_staples")
        self.assertEqual(
            result.segment_mix_analysis.concentration_status,
            "incomplete",
        )
        self.assertIsNone(result.segment_mix_analysis.concentration_index)
        self.assertEqual(result.classification_basis, "sic_code_only")

    def test_invalid_sic_and_blank_issuer_are_rejected(self):
        with self.assertRaisesRegex(ValueError, "one to four digits"):
            classify_equity_from_sic("20A0", "Example Co")
        with self.assertRaisesRegex(ValueError, "must not be blank"):
            classify_equity_from_sic("2080", "  ")


if __name__ == "__main__":
    unittest.main()
