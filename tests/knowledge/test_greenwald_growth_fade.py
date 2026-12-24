"""Tests for explicit-assumption Greenwald growth/fade valuation."""

import unittest
from datetime import datetime, timezone
from decimal import Decimal

from pydantic import ValidationError

from quantmind.knowledge._base import SourceRef
from quantmind.knowledge.greenwald import (
    EarningsPowerValuation,
    GreenwaldAnalystAssumption,
)
from quantmind.knowledge.greenwald_growth_fade import (
    GreenwaldGrowthFadeValuation,
    build_greenwald_growth_fade_valuation,
)
from quantmind.knowledge.greenwald_valuation import (
    GreenwaldEarningsPowerBridge,
)


def _assumption(name: str, value: str, unit: str) -> GreenwaldAnalystAssumption:
    return GreenwaldAnalystAssumption(
        name=name,
        value=value,
        unit=unit,
        rationale=f"Explicit analyst input: {name}.",
        as_of=datetime(2026, 12, 24, tzinfo=timezone.utc),
        source=SourceRef(kind="manual", uri=f"research://assumptions/{name}"),
    )


def _bridge() -> GreenwaldEarningsPowerBridge:
    as_of = datetime(2026, 12, 24, tzinfo=timezone.utc)
    return GreenwaldEarningsPowerBridge(
        metric_name="Operating earnings",
        period="FY2025",
        unit="USD millions",
        valuation=EarningsPowerValuation(
            as_of=as_of,
            source=SourceRef(kind="manual", uri="research://epv"),
            company="Example Co",
            reported_operating_earnings=Decimal("100"),
            normalized_tax_rate=Decimal("0.25"),
            maintenance_capex_after_tax=Decimal("10"),
            capitalization_rate=Decimal("0.10"),
            net_debt=Decimal("20"),
            diluted_shares=Decimal("10"),
        ),
        evidence_ids=["sec:operating-earnings"],
        assumption_names=[
            "tax",
            "maintenance",
            "capitalization",
            "net_debt",
            "shares",
        ],
    )


def _build(**overrides):
    values = {
        "annual_growth_assumptions": [
            _assumption("growth_year_1", "0.10", "ratio"),
            _assumption("growth_year_2", "0.05", "ratio"),
        ],
        "terminal_growth_assumption": _assumption(
            "terminal_growth", "0.02", "ratio"
        ),
        "discount_rate_assumption": _assumption(
            "discount_rate", "0.08", "ratio"
        ),
        "preferred_claims_assumption": _assumption(
            "preferred_claims", "5", "USD millions"
        ),
    }
    values.update(overrides)
    return build_greenwald_growth_fade_valuation(_bridge(), **values)


class GreenwaldGrowthFadeTests(unittest.TestCase):
    def test_builds_discounted_growth_fade_with_explicit_lineage(self):
        result = _build()

        self.assertEqual(
            result.projected_sustainable_earnings,
            [Decimal("71.5000"), Decimal("75.0750000")],
        )
        expected_terminal = (
            Decimal("75.0750000")
            * Decimal("1.02")
            / (Decimal("0.08") - Decimal("0.02"))
        )
        self.assertEqual(result.terminal_value, expected_terminal)
        self.assertEqual(
            result.enterprise_value,
            sum(result.discounted_annual_earnings)
            + result.discounted_terminal_value,
        )
        self.assertEqual(
            result.equity_value,
            result.enterprise_value - Decimal("20") - Decimal("5"),
        )
        self.assertEqual(
            result.value_per_share, result.equity_value / Decimal("10")
        )
        self.assertEqual(
            result.earnings_power_bridge.valuation.sustainable_earnings,
            Decimal("65.00"),
        )
        self.assertEqual(
            result.earnings_power_bridge.valuation.company, "Example Co"
        )
        self.assertEqual(len(result.annual_growth_assumptions), 2)

    def test_discount_rate_must_exceed_terminal_growth(self):
        with self.assertRaisesRegex(ValueError, "exceed terminal growth"):
            _build(
                discount_rate_assumption=_assumption(
                    "discount_rate", "0.02", "ratio"
                )
            )

    def test_preferred_claims_must_match_monetary_unit(self):
        with self.assertRaisesRegex(ValueError, "preferred claims"):
            _build(
                preferred_claims_assumption=_assumption(
                    "preferred_claims", "5", "EUR millions"
                )
            )

    def test_assumptions_must_match_epv_cutoff(self):
        stale = GreenwaldAnalystAssumption(
            name="growth_year_1",
            value="0.10",
            unit="ratio",
            rationale="Stale assumption.",
            as_of=datetime(2025, 12, 24, tzinfo=timezone.utc),
            source=SourceRef(kind="manual", uri="research://stale-growth"),
        )
        with self.assertRaisesRegex(ValueError, "match the EPV cutoff"):
            _build(
                annual_growth_assumptions=[
                    stale,
                    _assumption("growth_year_2", "0.05", "ratio"),
                ]
            )

    def test_output_rejects_tampered_projection(self):
        result = _build()
        with self.assertRaises(ValidationError):
            GreenwaldGrowthFadeValuation.model_validate(
                {
                    **result.model_dump(),
                    "enterprise_value": result.enterprise_value + Decimal("1"),
                }
            )


if __name__ == "__main__":
    unittest.main()
