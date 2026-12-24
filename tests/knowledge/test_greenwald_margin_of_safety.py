"""Tests for Greenwald market-price and margin-of-safety analysis."""

import unittest
from datetime import datetime, timezone
from decimal import Decimal

from pydantic import ValidationError

from quantmind.knowledge._base import SourceRef
from quantmind.knowledge.greenwald_franchise_value import (
    GreenwaldFranchiseValueAnalysis,
)
from quantmind.knowledge.greenwald_margin_of_safety import (
    GreenwaldMarginOfSafetyAnalysis,
    GreenwaldMarketPriceObservation,
    build_greenwald_margin_of_safety_analysis,
)


def _valuation(**overrides):
    values = {
        "company": "Example Co",
        "as_of": datetime(2026, 12, 24, tzinfo=timezone.utc),
        "period": "FY2025",
        "unit": "USD millions",
        "diluted_shares": Decimal("10"),
        "preferred_claims": Decimal("5"),
        "reproduction_net_asset_value": Decimal("100"),
        "reproduction_value_per_share": Decimal("10"),
        "earnings_power_equity_value": Decimal("200"),
        "earnings_power_value_per_share": Decimal("20"),
        "franchise_value": Decimal("100"),
        "franchise_value_per_share": Decimal("10"),
        "evidence_ids": ["sec:assets", "sec:earnings"],
        "assumption_names": ["normalization", "replacement_cost"],
        "unresolved_comparison_ids": [],
    }
    values.update(overrides)
    return GreenwaldFranchiseValueAnalysis(**values)


def _price(**overrides):
    values = {
        "company": "Example Co",
        "as_of": datetime(2026, 12, 24, tzinfo=timezone.utc),
        "price_per_share": Decimal("12"),
        "currency": "USD",
        "source": SourceRef(kind="manual", uri="research://market-price"),
        "evidence_id": "market:close",
    }
    values.update(overrides)
    return GreenwaldMarketPriceObservation(**values)


class GreenwaldMarginOfSafetyTests(unittest.TestCase):
    def test_computes_maximum_entry_and_discount(self):
        result = build_greenwald_margin_of_safety_analysis(
            _valuation(),
            _price(),
            reference_basis="earnings_power",
            required_margin_of_safety=Decimal("0.25"),
            margin_of_safety_assumption_name="required_discount",
        )
        self.assertEqual(result.reference_value_per_share, Decimal("20"))
        self.assertEqual(result.maximum_entry_price_per_share, Decimal("15.00"))
        self.assertEqual(result.implied_discount_to_reference, Decimal("0.4"))
        self.assertEqual(result.status, "meets_threshold")
        self.assertIn("market:close", [result.market_price_evidence_id])
        self.assertIn("required_discount", result.assumption_names)

    def test_rejects_internally_inconsistent_result(self):
        result = build_greenwald_margin_of_safety_analysis(
            _valuation(),
            _price(),
            reference_basis="earnings_power",
            required_margin_of_safety=Decimal("0.25"),
            margin_of_safety_assumption_name="required_discount",
        )
        values = result.model_dump()
        values["maximum_entry_price_per_share"] = Decimal("99")
        with self.assertRaisesRegex(ValidationError, "maximum entry price"):
            GreenwaldMarginOfSafetyAnalysis(**values)

    def test_reproduction_reference_can_fail_threshold(self):
        result = build_greenwald_margin_of_safety_analysis(
            _valuation(),
            _price(),
            reference_basis="reproduction",
            required_margin_of_safety=Decimal("0.2"),
            margin_of_safety_assumption_name="required_discount",
        )
        self.assertEqual(result.maximum_entry_price_per_share, Decimal("8.0"))
        self.assertEqual(result.status, "does_not_meet_threshold")

    def test_non_positive_reference_is_not_assessed(self):
        result = build_greenwald_margin_of_safety_analysis(
            _valuation(earnings_power_value_per_share=Decimal("-1")),
            _price(),
            reference_basis="earnings_power",
            required_margin_of_safety=Decimal("0.2"),
            margin_of_safety_assumption_name="required_discount",
        )
        self.assertEqual(result.status, "not_assessed")
        self.assertIsNone(result.maximum_entry_price_per_share)

    def test_rejects_company_or_cutoff_mismatch(self):
        with self.assertRaisesRegex(ValueError, "company names must match"):
            build_greenwald_margin_of_safety_analysis(
                _valuation(),
                _price(company="Other"),
                reference_basis="earnings_power",
                required_margin_of_safety=Decimal("0.2"),
                margin_of_safety_assumption_name="required_discount",
            )
        with self.assertRaisesRegex(ValueError, "cutoffs must match"):
            build_greenwald_margin_of_safety_analysis(
                _valuation(),
                _price(as_of=datetime(2026, 12, 23, tzinfo=timezone.utc)),
                reference_basis="earnings_power",
                required_margin_of_safety=Decimal("0.2"),
                margin_of_safety_assumption_name="required_discount",
            )


if __name__ == "__main__":
    unittest.main()
