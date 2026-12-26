"""Tests for Greenwald market-price and margin-of-safety analysis."""

import unittest
from datetime import datetime, timezone
from decimal import Decimal

from pydantic import ValidationError

from quantmind.knowledge._base import SourceRef
from quantmind.knowledge.greenwald import GreenwaldAnalystAssumption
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
        "diluted_shares_unit": "million shares",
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


def _margin_assumption(**overrides):
    values = {
        "name": "required_discount",
        "value": "0.25",
        "unit": "ratio",
        "rationale": "Explicit minimum discount policy for this sensitivity.",
        "as_of": datetime(2026, 12, 24, tzinfo=timezone.utc),
        "source": SourceRef(kind="manual", uri="research://margin-policy"),
    }
    values.update(overrides)
    return GreenwaldAnalystAssumption(**values)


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
    def test_market_price_rejects_blank_evidence_id(self):
        for evidence_id in ("", "  "):
            with self.subTest(evidence_id=evidence_id):
                with self.assertRaisesRegex(
                    ValidationError,
                    "market-price evidence_id must not be blank",
                ):
                    _price(evidence_id=evidence_id)

    def test_market_price_rejects_blank_company(self):
        with self.assertRaisesRegex(
            ValidationError, "market-price company must not be blank"
        ):
            _price(company="  ")

    def test_legacy_market_price_payload_defaults_new_provenance_fields(self):
        payload = _price().model_dump()
        for field in (
            "price_basis",
            "provider_symbol",
            "exchange",
            "retrieved_at",
            "exchange_timezone",
            "dividends",
            "stock_splits",
            "provider_close",
            "adjusted_close",
        ):
            payload.pop(field, None)
        legacy = GreenwaldMarketPriceObservation.model_validate(payload)
        self.assertEqual(legacy.price_basis, "raw_close")
        self.assertIsNone(legacy.provider_symbol)
        self.assertIsNone(legacy.exchange)
        self.assertIsNone(legacy.retrieved_at)
        self.assertIsNone(legacy.exchange_timezone)
        self.assertIsNone(legacy.dividends)
        self.assertIsNone(legacy.stock_splits)
        self.assertIsNone(legacy.provider_close)
        self.assertIsNone(legacy.adjusted_close)

    def test_serialized_analysis_rejects_blank_company(self):
        result = build_greenwald_margin_of_safety_analysis(
            _valuation(),
            _price(),
            reference_basis="earnings_power",
            margin_of_safety_assumption=_margin_assumption(),
        )
        payload = result.model_dump()
        payload["company"] = "  "
        with self.assertRaisesRegex(
            ValidationError, "margin-of-safety company must not be blank"
        ):
            GreenwaldMarginOfSafetyAnalysis.model_validate(payload)

    def test_serialized_analysis_rejects_blank_and_duplicate_lineage(self):
        result = build_greenwald_margin_of_safety_analysis(
            _valuation(),
            _price(),
            reference_basis="earnings_power",
            margin_of_safety_assumption=_margin_assumption(),
        )
        for field_name in ("valuation_evidence_ids", "assumption_names"):
            with self.subTest(field_name=field_name, invalid="blank"):
                payload = result.model_dump()
                payload[field_name] = list(payload[field_name]) + ["  "]
                with self.assertRaisesRegex(
                    ValidationError,
                    f"{field_name} must not contain blank values",
                ):
                    GreenwaldMarginOfSafetyAnalysis.model_validate(payload)
            with self.subTest(field_name=field_name, invalid="duplicate"):
                payload = result.model_dump()
                payload[field_name] = list(payload[field_name]) + [
                    payload[field_name][0]
                ]
                with self.assertRaisesRegex(
                    ValidationError, f"{field_name} must be unique"
                ):
                    GreenwaldMarginOfSafetyAnalysis.model_validate(payload)

    def test_serialized_analysis_rejects_blank_market_price_evidence_id(self):
        result = build_greenwald_margin_of_safety_analysis(
            _valuation(),
            _price(),
            reference_basis="earnings_power",
            margin_of_safety_assumption=_margin_assumption(),
        )
        payload = result.model_dump()
        payload["market_price_evidence_id"] = "  "
        with self.assertRaisesRegex(
            ValidationError, "market_price_evidence_id must not be blank"
        ):
            GreenwaldMarginOfSafetyAnalysis.model_validate(payload)

    def test_computes_maximum_entry_and_discount(self):
        result = build_greenwald_margin_of_safety_analysis(
            _valuation(),
            _price(),
            reference_basis="earnings_power",
            margin_of_safety_assumption=_margin_assumption(),
        )
        self.assertEqual(result.reference_value_per_share, Decimal("20"))
        self.assertEqual(result.maximum_entry_price_per_share, Decimal("15.00"))
        self.assertEqual(result.implied_discount_to_reference, Decimal("0.4"))
        self.assertEqual(result.status, "meets_threshold")
        self.assertIn("market:close", [result.market_price_evidence_id])
        self.assertIn("required_discount", result.assumption_names)
        self.assertEqual(result.margin_of_safety_assumption.value, "0.25")

    def test_rejects_internally_inconsistent_result(self):
        result = build_greenwald_margin_of_safety_analysis(
            _valuation(),
            _price(),
            reference_basis="earnings_power",
            margin_of_safety_assumption=_margin_assumption(),
        )
        values = result.model_dump()
        values["maximum_entry_price_per_share"] = Decimal("99")
        with self.assertRaisesRegex(ValidationError, "maximum entry price"):
            GreenwaldMarginOfSafetyAnalysis(**values)

    def test_assumption_value_is_used_and_cutoff_must_match(self):
        result = build_greenwald_margin_of_safety_analysis(
            _valuation(),
            _price(),
            reference_basis="earnings_power",
            margin_of_safety_assumption=_margin_assumption(value="0.30"),
        )
        self.assertEqual(result.required_margin_of_safety, Decimal("0.30"))
        with self.assertRaisesRegex(ValueError, "cutoff must match valuation"):
            build_greenwald_margin_of_safety_analysis(
                _valuation(),
                _price(),
                reference_basis="earnings_power",
                margin_of_safety_assumption=_margin_assumption(
                    as_of=datetime(2026, 12, 23, tzinfo=timezone.utc)
                ),
            )

    def test_reproduction_reference_can_fail_threshold(self):
        result = build_greenwald_margin_of_safety_analysis(
            _valuation(),
            _price(),
            reference_basis="reproduction",
            margin_of_safety_assumption=_margin_assumption(),
        )
        self.assertEqual(result.maximum_entry_price_per_share, Decimal("7.50"))
        self.assertEqual(result.status, "does_not_meet_threshold")

    def test_non_positive_reference_is_not_assessed(self):
        result = build_greenwald_margin_of_safety_analysis(
            _valuation(
                earnings_power_equity_value=Decimal("-10"),
                earnings_power_value_per_share=Decimal("-1"),
                franchise_value=Decimal("-110"),
                franchise_value_per_share=Decimal("-11"),
            ),
            _price(),
            reference_basis="earnings_power",
            margin_of_safety_assumption=_margin_assumption(),
        )
        self.assertEqual(result.status, "not_assessed")
        self.assertIsNone(result.maximum_entry_price_per_share)

    def test_market_price_currency_must_be_three_letters(self):
        for currency in ("US", "USDD", "U$D", "123"):
            with self.subTest(currency=currency):
                with self.assertRaises(ValidationError):
                    _price(currency=currency)

    def test_serialized_analysis_currency_must_be_three_letters(self):
        result = build_greenwald_margin_of_safety_analysis(
            _valuation(),
            _price(),
            reference_basis="earnings_power",
            margin_of_safety_assumption=_margin_assumption(),
        )
        payload = result.model_dump()
        payload["currency"] = "U$D"
        with self.assertRaises(ValidationError):
            GreenwaldMarginOfSafetyAnalysis.model_validate(payload)

    def test_currency_code_must_match_exactly(self):
        with self.assertRaisesRegex(ValueError, "currency must match"):
            build_greenwald_margin_of_safety_analysis(
                _valuation(unit="EUR millions"),
                _price(),
                reference_basis="earnings_power",
                margin_of_safety_assumption=_margin_assumption(),
            )

    def test_margin_assumption_must_be_dimensionless(self):
        with self.assertRaisesRegex(
            ValueError, "assumption unit must be dimensionless"
        ):
            build_greenwald_margin_of_safety_analysis(
                _valuation(),
                _price(),
                reference_basis="earnings_power",
                margin_of_safety_assumption=_margin_assumption(
                    unit="USD millions"
                ),
            )

    def test_serialized_result_rejects_non_dimensionless_assumption(self):
        result = build_greenwald_margin_of_safety_analysis(
            _valuation(),
            _price(),
            reference_basis="earnings_power",
            margin_of_safety_assumption=_margin_assumption(),
        )
        payload = result.model_dump()
        payload["margin_of_safety_assumption"]["unit"] = "USD"
        with self.assertRaisesRegex(
            ValidationError, "assumption unit must be dimensionless"
        ):
            GreenwaldMarginOfSafetyAnalysis(**payload)

    def test_subsequent_market_price_requires_explicit_opt_in(self):
        valuation_cutoff = datetime(2026, 9, 30, tzinfo=timezone.utc)
        valuation = _valuation(as_of=valuation_cutoff)
        price = _price(as_of=datetime(2026, 12, 24, tzinfo=timezone.utc))
        assumption = _margin_assumption(as_of=valuation_cutoff)

        with self.assertRaisesRegex(
            ValueError, "allow_subsequent_market_price=True"
        ):
            build_greenwald_margin_of_safety_analysis(
                valuation,
                price,
                reference_basis="earnings_power",
                margin_of_safety_assumption=assumption,
            )

        result = build_greenwald_margin_of_safety_analysis(
            valuation,
            price,
            reference_basis="earnings_power",
            margin_of_safety_assumption=assumption,
            allow_subsequent_market_price=True,
        )
        self.assertEqual(result.as_of, valuation_cutoff)
        self.assertEqual(result.market_price_as_of, price.as_of)

    def test_subsequent_market_price_cannot_predate_valuation_cutoff(self):
        valuation_cutoff = datetime(2026, 9, 30, tzinfo=timezone.utc)
        with self.assertRaisesRegex(ValueError, "must not predate"):
            build_greenwald_margin_of_safety_analysis(
                _valuation(as_of=valuation_cutoff),
                _price(as_of=datetime(2026, 9, 29, tzinfo=timezone.utc)),
                reference_basis="earnings_power",
                margin_of_safety_assumption=_margin_assumption(
                    as_of=valuation_cutoff
                ),
                allow_subsequent_market_price=True,
            )

    def test_serialized_analysis_rejects_price_before_valuation_cutoff(self):
        result = build_greenwald_margin_of_safety_analysis(
            _valuation(),
            _price(),
            reference_basis="earnings_power",
            margin_of_safety_assumption=_margin_assumption(),
        )
        payload = result.model_dump()
        payload["market_price_as_of"] = datetime(
            2026, 12, 23, tzinfo=timezone.utc
        )
        payload["as_of"] = datetime(2026, 12, 24, tzinfo=timezone.utc)
        with self.assertRaisesRegex(
            ValidationError, "must not predate valuation cutoff"
        ):
            GreenwaldMarginOfSafetyAnalysis.model_validate(payload)

    def test_legacy_analysis_without_market_price_date_remains_readable(self):
        result = build_greenwald_margin_of_safety_analysis(
            _valuation(),
            _price(),
            reference_basis="earnings_power",
            margin_of_safety_assumption=_margin_assumption(),
        )
        payload = result.model_dump()
        payload.pop("market_price_as_of")
        legacy = GreenwaldMarginOfSafetyAnalysis.model_validate(payload)
        self.assertIsNone(legacy.market_price_as_of)

    def test_rejects_company_or_cutoff_mismatch(self):
        with self.assertRaisesRegex(ValueError, "company names must match"):
            build_greenwald_margin_of_safety_analysis(
                _valuation(),
                _price(company="Other"),
                reference_basis="earnings_power",
                margin_of_safety_assumption=_margin_assumption(),
            )
        with self.assertRaisesRegex(ValueError, "cutoffs must match"):
            build_greenwald_margin_of_safety_analysis(
                _valuation(),
                _price(as_of=datetime(2026, 12, 23, tzinfo=timezone.utc)),
                reference_basis="earnings_power",
                margin_of_safety_assumption=_margin_assumption(),
            )


if __name__ == "__main__":
    unittest.main()
