"""Tests for explicit Greenwald valuation scenario analysis."""

import unittest
from datetime import datetime, timezone
from decimal import Decimal

from quantmind.knowledge._base import SourceRef
from quantmind.knowledge.greenwald import (
    AssetValuation,
    AssetValueLine,
    EarningsPowerValuation,
)
from quantmind.knowledge.greenwald_asset_valuation import (
    GreenwaldAssetValueBridge,
)
from quantmind.knowledge.greenwald_scenarios import (
    GreenwaldValuationScenario,
    build_greenwald_valuation_scenarios,
)
from quantmind.knowledge.greenwald_valuation import (
    GreenwaldEarningsPowerBridge,
)


def _inputs():
    as_of = datetime(2026, 12, 24, tzinfo=timezone.utc)
    asset = GreenwaldAssetValueBridge(
        unit="USD millions",
        valuation=AssetValuation(
            as_of=as_of,
            source=SourceRef(kind="manual", uri="research://assets"),
            company="Example Co",
            valuation_basis="reproduction",
            business_viability="viable",
            assets=[
                AssetValueLine(
                    name="Property",
                    reported_value=Decimal("100"),
                    adjusted_value=Decimal("120"),
                    adjustment_rationale="Replacement cost estimate.",
                ),
                AssetValueLine(
                    name="Cash",
                    reported_value=Decimal("30"),
                    adjusted_value=Decimal("30"),
                ),
            ],
            total_liabilities=Decimal("50"),
            preferred_claims=Decimal("5"),
            diluted_shares=Decimal("10"),
        ),
        evidence_ids=["sec:assets", "sec:claims"],
        assumption_names=["replacement_cost"],
    )
    epv = GreenwaldEarningsPowerBridge(
        metric_name="Operating earnings",
        period="FY2025",
        unit="USD millions",
        valuation=EarningsPowerValuation(
            as_of=as_of,
            source=SourceRef(kind="manual", uri="research://earnings"),
            company="Example Co",
            reported_operating_earnings=Decimal("100"),
            normalized_tax_rate=Decimal("0.25"),
            maintenance_capex_after_tax=Decimal("10"),
            capitalization_rate=Decimal("0.10"),
            net_debt=Decimal("20"),
            diluted_shares=Decimal("10"),
        ),
        evidence_ids=["sec:earnings"],
        assumption_names=["tax", "maintenance", "cap_rate", "net_debt"],
    )
    return asset, epv


def _scenario(**overrides):
    values = {
        "name": "base",
        "rationale": "Explicit baseline sensitivity case.",
        "normalized_earnings_multiplier": Decimal("1"),
        "normalized_tax_rate": Decimal("0.25"),
        "maintenance_capex_after_tax": Decimal("10"),
        "capitalization_rate": Decimal("0.10"),
        "net_debt": Decimal("20"),
        "reproduction_nav_adjustment": Decimal("0"),
        "assumption_names": [
            "earnings_scale",
            "tax",
            "maintenance",
            "cap_rate",
            "net_debt",
            "nav_haircut",
        ],
    }
    values.update(overrides)
    return GreenwaldValuationScenario(**values)


class GreenwaldValuationScenarioTests(unittest.TestCase):
    def test_base_scenario_reconciles_with_franchise_value_bridge(self):
        asset, epv = _inputs()
        result = build_greenwald_valuation_scenarios(asset, epv, [_scenario()])[
            0
        ]
        self.assertEqual(result.normalized_operating_earnings, Decimal("100"))
        self.assertEqual(result.sustainable_earnings, Decimal("65.00"))
        self.assertEqual(result.earnings_power_enterprise_value, Decimal("650"))
        self.assertEqual(result.earnings_power_equity_value, Decimal("625"))
        self.assertEqual(result.reproduction_net_asset_value, Decimal("95"))
        self.assertEqual(result.franchise_value, Decimal("530"))
        self.assertEqual(result.franchise_value_per_share, Decimal("53"))
        self.assertEqual(
            result.evidence_ids, ["sec:assets", "sec:claims", "sec:earnings"]
        )

    def test_scenario_changes_are_explicit_and_traceable(self):
        asset, epv = _inputs()
        scenario = _scenario(
            name="downside",
            normalized_earnings_multiplier=Decimal("0.8"),
            normalized_tax_rate=Decimal("0.30"),
            maintenance_capex_after_tax=Decimal("15"),
            capitalization_rate=Decimal("0.12"),
            net_debt=Decimal("30"),
            reproduction_nav_adjustment=Decimal("-10"),
            assumption_names=[
                "earnings_downside",
                "tax_downside",
                "maintenance_up",
                "cap_rate_up",
                "debt_up",
                "asset_haircut",
            ],
        )
        result = build_greenwald_valuation_scenarios(asset, epv, [scenario])[0]
        self.assertEqual(result.normalized_operating_earnings, Decimal("80.0"))
        self.assertEqual(result.reproduction_net_asset_value, Decimal("85"))
        self.assertEqual(result.assumption_names, scenario.assumption_names)

    def test_requires_unique_scenario_names(self):
        asset, epv = _inputs()
        with self.assertRaisesRegex(
            ValueError, "scenario names must be unique"
        ):
            build_greenwald_valuation_scenarios(
                asset, epv, [_scenario(), _scenario()]
            )

    def test_requires_six_unique_assumption_names(self):
        with self.assertRaisesRegex(ValueError, "six unique names"):
            _scenario(assumption_names=["same"] * 6)

    def test_rejects_mismatched_company(self):
        asset, epv = _inputs()
        invalid = epv.model_copy(
            update={
                "valuation": epv.valuation.model_copy(
                    update={"company": "Other"}
                )
            },
        )
        with self.assertRaisesRegex(ValueError, "company names must match"):
            build_greenwald_valuation_scenarios(asset, invalid, [_scenario()])


if __name__ == "__main__":
    unittest.main()
