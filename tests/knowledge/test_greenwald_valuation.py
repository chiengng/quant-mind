"""Tests for the normalized-accounting to EPV bridge."""

import unittest
from datetime import datetime, timezone
from decimal import Decimal

from quantmind.knowledge._base import SourceRef
from quantmind.knowledge.greenwald import (
    GreenwaldAccountingAdjustment,
    GreenwaldAccountingNormalization,
    GreenwaldAnalystAssumption,
    GreenwaldEvidenceReference,
    GreenwaldNormalizedMetric,
)
from quantmind.knowledge.greenwald_margin_of_safety import (
    GreenwaldMarketPriceObservation,
)
from quantmind.knowledge.greenwald_reverse_valuation import (
    build_greenwald_reverse_valuation,
)
from quantmind.knowledge.greenwald_valuation import (
    build_greenwald_earnings_power_bridge,
)


def _normalization() -> GreenwaldAccountingNormalization:
    provenance = {
        "as_of": datetime(2026, 12, 20, tzinfo=timezone.utc),
        "source": SourceRef(kind="manual", uri="research://epv-bridge"),
    }
    assumptions = {
        "tax": ("0.25", "ratio"),
        "maintenance": ("15", "USD millions"),
        "cap_rate": ("0.10", "dimensionless"),
        "debt": ("50", "USD millions"),
        "shares": ("10", "million shares"),
        "cycle": ("-5", "USD millions"),
    }
    return GreenwaldAccountingNormalization(
        **provenance,
        company="Example Co",
        evidence=[
            GreenwaldEvidenceReference(
                evidence_id="sec:operating-income",
                relationship="supports",
                interpretation="Reported operating income.",
            ),
            GreenwaldEvidenceReference(
                evidence_id="sec:restructuring",
                relationship="context",
                interpretation="Disclosed restructuring charge.",
            ),
        ],
        assumptions=[
            GreenwaldAnalystAssumption(
                name=name,
                value=value[0],
                unit=value[1],
                rationale="Explicit analyst input for the EPV case.",
                as_of=provenance["as_of"],
                source=provenance["source"],
            )
            for name, value in assumptions.items()
        ],
        metrics=[
            GreenwaldNormalizedMetric(
                name="Operating earnings",
                reported_value=Decimal("100"),
                unit="USD millions",
                period="FY2025",
                evidence_ids=["sec:operating-income"],
                selection_rationale="Selected the filed annual statement.",
                adjustments=[
                    GreenwaldAccountingAdjustment(
                        description="Remove restructuring charge",
                        amount=Decimal("8"),
                        unit="USD millions",
                        period="FY2025",
                        rationale="Separately disclosed charge.",
                        evidence_ids=["sec:restructuring"],
                    ),
                    GreenwaldAccountingAdjustment(
                        description="Normalize cyclical margin",
                        amount=Decimal("-5"),
                        unit="USD millions",
                        period="FY2025",
                        rationale="Through-cycle analyst estimate.",
                        assumption_names=["cycle"],
                    ),
                ],
            )
        ],
        unresolved_comparison_ids=["comparison:duplicate-income"],
    )


class GreenwaldEpvBridgeTests(unittest.TestCase):
    def _build(self, normalization=None, **overrides):
        inputs = {
            "metric_name": "Operating earnings",
            "period": "FY2025",
            "normalized_tax_rate": Decimal("0.25"),
            "maintenance_capex_after_tax": Decimal("15"),
            "capitalization_rate": Decimal("0.10"),
            "net_debt": Decimal("50"),
            "diluted_shares": Decimal("10"),
            "assumption_bindings": {
                "normalized_tax_rate": "tax",
                "maintenance_capex_after_tax": "maintenance",
                "capitalization_rate": "cap_rate",
                "net_debt": "debt",
                "diluted_shares": "shares",
            },
        }
        inputs.update(overrides)
        return build_greenwald_earnings_power_bridge(
            normalization or _normalization(), **inputs
        )

    def test_bridge_preserves_normalization_lineage_and_calculates_epv(self):
        bridge = self._build()
        self.assertEqual(
            bridge.valuation.normalized_operating_earnings, Decimal("103")
        )
        self.assertEqual(
            bridge.valuation.sustainable_earnings, Decimal("62.25")
        )
        self.assertEqual(bridge.valuation.enterprise_value, Decimal("622.5"))
        self.assertEqual(bridge.valuation.value_per_share, Decimal("57.25"))
        self.assertEqual(
            bridge.evidence_ids,
            ["sec:operating-income", "sec:restructuring"],
        )
        self.assertIn("cycle", bridge.assumption_names)
        self.assertEqual(bridge.normalized_metric, _normalization().metrics[0])
        self.assertEqual(
            bridge.assumption_bindings,
            {
                "normalized_tax_rate": "tax",
                "maintenance_capex_after_tax": "maintenance",
                "capitalization_rate": "cap_rate",
                "net_debt": "debt",
                "diluted_shares": "shares",
            },
        )
        self.assertEqual(
            bridge.unresolved_comparison_ids,
            ["comparison:duplicate-income"],
        )

    def test_bridge_retains_and_validates_normalized_metric_lineage(self):
        bridge = self._build()
        payload = bridge.model_dump()
        payload["normalized_metric"]["adjustments"][0]["evidence_ids"] = [
            "missing-evidence"
        ]
        with self.assertRaisesRegex(
            ValueError, "normalized_metric evidence IDs must be included"
        ):
            type(bridge).model_validate(payload)

        payload = bridge.model_dump()
        payload["normalized_metric"]["adjustments"][0]["amount"] = Decimal("9")
        with self.assertRaisesRegex(
            ValueError, "normalized_metric adjustments must match"
        ):
            type(bridge).model_validate(payload)

    def test_bridge_retains_and_validates_epv_assumption_bindings(self):
        bridge = self._build()
        payload = bridge.model_dump()
        payload["assumption_bindings"]["normalized_tax_rate"] = "maintenance"
        with self.assertRaisesRegex(
            ValueError, "each required EPV input exactly once"
        ):
            type(bridge).model_validate(payload)

        payload = bridge.model_dump()
        payload["assumption_bindings"]["normalized_tax_rate"] = "unattached"
        with self.assertRaisesRegex(
            ValueError, "must be included in bridge assumption_names"
        ):
            type(bridge).model_validate(payload)

        payload = bridge.model_dump()
        del payload["assumption_bindings"]["net_debt"]
        with self.assertRaisesRegex(
            ValueError, "each required EPV input exactly once"
        ):
            type(bridge).model_validate(payload)

    def test_bridge_rejects_whitespace_identity_fields(self):
        bridge = self._build()
        for field_name in ("metric_name", "period", "unit"):
            with self.subTest(field_name=field_name):
                payload = bridge.model_dump()
                payload[field_name] = "  "
                with self.assertRaisesRegex(
                    ValueError, f"{field_name} must not be blank"
                ):
                    type(bridge).model_validate(payload)

    def test_serialized_bridge_rejects_blank_lineage_values(self):
        bridge = self._build()
        for field_name in (
            "evidence_ids",
            "assumption_names",
            "unresolved_comparison_ids",
        ):
            with self.subTest(field_name=field_name):
                payload = bridge.model_dump()
                payload[field_name] = list(payload[field_name]) + ["  "]
                with self.assertRaisesRegex(
                    ValueError, f"{field_name} must not contain blank values"
                ):
                    type(bridge).model_validate(payload)

    def test_bridge_reads_older_artifacts_without_optional_lineage(self):
        payload = self._build().model_dump()
        payload.pop("normalized_metric")
        payload.pop("assumption_bindings")
        bridge = type(self._build()).model_validate(payload)
        self.assertIsNone(bridge.normalized_metric)
        self.assertIsNone(bridge.assumption_bindings)

    def test_normalization_rejects_adjustment_unit_mismatch(self):
        with self.assertRaisesRegex(ValueError, "unit must match metric unit"):
            GreenwaldNormalizedMetric(
                name="Operating earnings",
                reported_value=Decimal("100"),
                unit="USD millions",
                period="FY2025",
                evidence_ids=["sec:operating-income"],
                selection_rationale="Selected the filed annual statement.",
                adjustments=[
                    GreenwaldAccountingAdjustment(
                        description="Mismatched unit",
                        amount=Decimal("5"),
                        unit="USD thousands",
                        period="FY2025",
                        rationale="Invalid comparison.",
                        evidence_ids=["sec:restructuring"],
                    )
                ],
            )

    def test_normalization_rejects_adjustment_period_mismatch(self):
        with self.assertRaisesRegex(
            ValueError, "period must match metric period"
        ):
            GreenwaldNormalizedMetric(
                name="Operating earnings",
                reported_value=Decimal("100"),
                unit="USD millions",
                period="FY2025",
                evidence_ids=["sec:operating-income"],
                selection_rationale="Selected the filed annual statement.",
                adjustments=[
                    GreenwaldAccountingAdjustment(
                        description="Mismatched period",
                        amount=Decimal("5"),
                        unit="USD millions",
                        period="FY2024",
                        rationale="Invalid comparison.",
                        evidence_ids=["sec:restructuring"],
                    )
                ],
            )

    def test_bridge_rejects_assumption_cutoff_mismatch(self):
        normalization = _normalization()
        assumptions = [
            item.model_copy(
                update={"as_of": datetime(2026, 12, 19, tzinfo=timezone.utc)}
            )
            if item.name == "tax"
            else item
            for item in normalization.assumptions
        ]
        invalid = normalization.model_copy(update={"assumptions": assumptions})
        with self.assertRaisesRegex(
            ValueError, "must match normalization cutoff"
        ):
            self._build(normalization=invalid)

    def test_bridge_rejects_assumption_value_mismatch(self):
        with self.assertRaisesRegex(ValueError, "does not match"):
            self._build(normalized_tax_rate=Decimal("0.30"))

    def test_bridge_rejects_monetary_assumption_unit_mismatch(self):
        normalization = _normalization()
        assumptions = [
            item.model_copy(update={"unit": "USD thousands"})
            if item.name == "maintenance"
            else item
            for item in normalization.assumptions
        ]
        invalid = normalization.model_copy(update={"assumptions": assumptions})
        with self.assertRaisesRegex(ValueError, "must use unit 'USD millions'"):
            self._build(normalization=invalid)

    def test_bridge_rejects_dimensionless_assumption_unit_mismatch(self):
        normalization = _normalization()
        assumptions = [
            item.model_copy(update={"unit": "USD millions"})
            if item.name == "tax"
            else item
            for item in normalization.assumptions
        ]
        invalid = normalization.model_copy(update={"assumptions": assumptions})
        with self.assertRaisesRegex(ValueError, "must use unit"):
            self._build(normalization=invalid)

    def test_bridge_rejects_share_count_scale_mismatch(self):
        normalization = _normalization()
        assumptions = [
            item.model_copy(update={"unit": "shares"})
            if item.name == "shares"
            else item
            for item in normalization.assumptions
        ]
        invalid = normalization.model_copy(update={"assumptions": assumptions})
        with self.assertRaisesRegex(
            ValueError, "must use unit 'million shares'"
        ):
            self._build(normalization=invalid)

    def test_bridge_rejects_missing_assumption_binding(self):
        bindings = {
            "normalized_tax_rate": "tax",
            "maintenance_capex_after_tax": "maintenance",
        }
        with self.assertRaisesRegex(ValueError, "exactly once"):
            self._build(assumption_bindings=bindings)

    def test_bridge_requires_one_metric_for_name_and_period(self):
        with self.assertRaisesRegex(ValueError, "exactly one"):
            self._build(period="FY2024")


if __name__ == "__main__":
    unittest.main()


class GreenwaldReverseValuationTests(unittest.TestCase):
    def _market_price(self, price="57.25", **overrides):
        values = {
            "company": "Example Co",
            "as_of": datetime(2026, 12, 24, tzinfo=timezone.utc),
            "price_per_share": Decimal(price),
            "currency": "USD",
            "source": SourceRef(
                kind="manual", uri="research://market-price-observation"
            ),
            "evidence_id": "market:example-close",
        }
        values.update(overrides)
        return GreenwaldMarketPriceObservation(**values)

    def test_reverse_valuation_reconciles_to_base_epv_at_base_price(self):
        bridge = GreenwaldEpvBridgeTests()._build()
        result = build_greenwald_reverse_valuation(bridge, self._market_price())
        self.assertEqual(
            result.implied_normalized_operating_earnings, Decimal("103")
        )
        self.assertEqual(result.implied_earnings_multiplier, Decimal("1"))
        self.assertEqual(result.required_earnings_increase, Decimal("0"))
        self.assertEqual(result.implied_equity_value, Decimal("572.50"))

    def test_reverse_valuation_solves_the_earnings_hurdle(self):
        bridge = GreenwaldEpvBridgeTests()._build()
        result = build_greenwald_reverse_valuation(
            bridge, self._market_price(price="80")
        )
        expected = (
            (Decimal("80") * Decimal("10") + Decimal("50")) * Decimal("0.10")
            + Decimal("15")
        ) / Decimal("0.75")
        self.assertEqual(result.implied_normalized_operating_earnings, expected)
        self.assertEqual(
            result.required_earnings_increase,
            expected - Decimal("103"),
        )
        self.assertGreater(result.implied_earnings_multiplier, Decimal("1"))

    def test_reverse_valuation_preserves_later_market_price_date(self):
        bridge = GreenwaldEpvBridgeTests()._build()
        later = self._market_price(
            as_of=datetime(2026, 12, 24, 21, 0, tzinfo=timezone.utc)
        )
        result = build_greenwald_reverse_valuation(bridge, later)
        self.assertEqual(result.market_price.as_of, later.as_of)
        self.assertEqual(
            result.earnings_power.valuation.as_of, bridge.valuation.as_of
        )

    def test_reverse_valuation_rejects_mismatched_company_and_earlier_price(
        self,
    ):
        bridge = GreenwaldEpvBridgeTests()._build()
        with self.assertRaisesRegex(ValueError, "company must match"):
            build_greenwald_reverse_valuation(
                bridge, self._market_price(company="Different Co")
            )
        with self.assertRaisesRegex(ValueError, "must not predate"):
            build_greenwald_reverse_valuation(
                bridge,
                self._market_price(
                    as_of=datetime(2026, 12, 19, tzinfo=timezone.utc)
                ),
            )

    def test_reverse_result_rejects_inconsistent_derived_value(self):
        bridge = GreenwaldEpvBridgeTests()._build()
        result = build_greenwald_reverse_valuation(
            bridge, self._market_price(price="80")
        )
        payload = result.model_dump()
        payload["implied_normalized_operating_earnings"] += Decimal("1")
        with self.assertRaisesRegex(
            ValueError, "implied_normalized_operating_earnings is inconsistent"
        ):
            type(result).model_validate(payload)
