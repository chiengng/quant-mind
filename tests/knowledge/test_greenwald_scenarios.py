"""Tests for explicit Greenwald valuation scenario analysis."""

import unittest
from datetime import datetime, timezone
from decimal import Decimal

from pydantic import ValidationError

from quantmind.knowledge._base import SourceRef
from quantmind.knowledge.greenwald import (
    AssetValuation,
    AssetValueLine,
    EarningsPowerValuation,
    GreenwaldAnalystAssumption,
)
from quantmind.knowledge.greenwald_asset_valuation import (
    GreenwaldAssetValueBridge,
    GreenwaldAssetValueInput,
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
        period="FY2025",
        diluted_shares_unit="million shares",
        valuation=AssetValuation(
            as_of=as_of,
            source=SourceRef(kind="manual", uri="research://assets"),
            company="Example Co",
            period="FY2025",
            valuation_basis="reproduction",
            business_viability="viable",
            unit="USD millions",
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
            diluted_shares_unit="million shares",
            diluted_shares=Decimal("10"),
        ),
        asset_inputs=[
            GreenwaldAssetValueInput(
                name="Property",
                reported_value=Decimal("100"),
                adjusted_value=Decimal("120"),
                adjustment_rationale="Replacement cost estimate.",
                evidence_ids=["sec:assets"],
                adjustment_assumption_name="replacement_cost",
            ),
            GreenwaldAssetValueInput(
                name="Cash",
                reported_value=Decimal("30"),
                adjusted_value=Decimal("30"),
                evidence_ids=["sec:assets"],
            ),
        ],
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
        "unit": "USD millions",
        "normalized_earnings_multiplier": Decimal("1"),
        "normalized_tax_rate": Decimal("0.25"),
        "maintenance_capex_after_tax": Decimal("10"),
        "capitalization_rate": Decimal("0.10"),
        "net_debt": Decimal("20"),
        "reproduction_nav_adjustment": Decimal("0"),
    }
    values.update(overrides)
    as_of = datetime(2026, 12, 24, tzinfo=timezone.utc)
    source = SourceRef(kind="manual", uri="research://scenario-assumptions")
    binding_names = {
        "normalized_earnings_multiplier": "earnings_scale",
        "normalized_tax_rate": "tax",
        "maintenance_capex_after_tax": "maintenance",
        "capitalization_rate": "cap_rate",
        "net_debt": "net_debt",
        "reproduction_nav_adjustment": "nav_haircut",
    }
    values["assumption_bindings"] = {
        field: GreenwaldAnalystAssumption(
            name=name,
            value=str(values[field]),
            unit=(
                "dimensionless"
                if field
                in {
                    "normalized_earnings_multiplier",
                    "normalized_tax_rate",
                    "capitalization_rate",
                }
                else "USD millions"
            ),
            rationale=f"Explicit scenario input for {field}.",
            as_of=as_of,
            source=source,
        )
        for field, name in binding_names.items()
    }
    return GreenwaldValuationScenario(**values)


class GreenwaldValuationScenarioTests(unittest.TestCase):
    def test_requires_matching_reporting_period(self):
        asset, epv = _inputs()
        mismatched = epv.model_copy(update={"period": "FY2024"})
        with self.assertRaisesRegex(ValueError, "reporting periods must match"):
            build_greenwald_valuation_scenarios(
                asset, mismatched, [_scenario()]
            )

    def test_result_records_baseline_earnings_and_share_scale(self):
        asset, epv = _inputs()
        result = build_greenwald_valuation_scenarios(asset, epv, [_scenario()])[
            0
        ]
        self.assertEqual(
            result.base_normalized_operating_earnings, Decimal("100")
        )
        self.assertEqual(result.diluted_shares_unit, "million shares")

    def test_result_rejects_blank_company_and_period(self):
        asset, epv = _inputs()
        result = build_greenwald_valuation_scenarios(asset, epv, [_scenario()])[
            0
        ]
        for field_name in ("company", "period"):
            with self.subTest(field_name=field_name):
                payload = result.model_dump()
                payload[field_name] = "  "
                with self.assertRaisesRegex(
                    ValidationError, f"{field_name} must not be blank"
                ):
                    type(result).model_validate(payload)

    def test_base_scenario_reconciles_with_franchise_value_bridge(self):
        asset, epv = _inputs()
        result = build_greenwald_valuation_scenarios(asset, epv, [_scenario()])[
            0
        ]
        self.assertEqual(
            result.base_normalized_operating_earnings, Decimal("100")
        )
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

    def test_result_rejects_normalized_earnings_multiplier_mismatch(self):
        asset, epv = _inputs()
        result = build_greenwald_valuation_scenarios(asset, epv, [_scenario()])[
            0
        ]
        payload = result.model_dump()
        payload["normalized_operating_earnings"] = Decimal("101")
        with self.assertRaisesRegex(
            ValidationError, "normalized_operating_earnings is inconsistent"
        ):
            type(result).model_validate(payload)

    def test_result_rejects_inconsistent_sustainable_earnings(self):
        asset, epv = _inputs()
        result = build_greenwald_valuation_scenarios(asset, epv, [_scenario()])[
            0
        ]
        payload = result.model_dump()
        payload["sustainable_earnings"] = Decimal("64")
        with self.assertRaisesRegex(
            ValidationError, "sustainable_earnings is inconsistent"
        ):
            type(result).model_validate(payload)

    def test_result_rejects_assumption_cutoff_mismatch(self):
        asset, epv = _inputs()
        result = build_greenwald_valuation_scenarios(asset, epv, [_scenario()])[
            0
        ]
        payload = result.model_dump()
        payload["assumption_bindings"]["normalized_tax_rate"]["as_of"] = (
            datetime(2026, 12, 23, tzinfo=timezone.utc)
        )
        with self.assertRaisesRegex(
            ValidationError, "must match result cutoff"
        ):
            type(result).model_validate(payload)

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
        )
        result = build_greenwald_valuation_scenarios(asset, epv, [scenario])[0]
        self.assertEqual(result.normalized_operating_earnings, Decimal("80.0"))
        self.assertEqual(result.reproduction_net_asset_value, Decimal("85"))
        self.assertEqual(len(result.assumption_bindings), 6)
        self.assertIn("normalized_tax_rate", result.assumption_bindings)

    def test_requires_unique_scenario_names(self):
        asset, epv = _inputs()
        with self.assertRaisesRegex(
            ValueError, "scenario names must be unique"
        ):
            build_greenwald_valuation_scenarios(
                asset, epv, [_scenario(), _scenario()]
            )

    def test_assumption_values_must_match_scenario_inputs(self):
        asset, epv = _inputs()
        scenario = _scenario()
        values = scenario.model_dump()
        values["assumption_bindings"]["normalized_tax_rate"]["value"] = "0.30"
        with self.assertRaisesRegex(
            ValidationError, "must match scenario input"
        ):
            GreenwaldValuationScenario(**values)

    def test_assumptions_must_match_information_cutoff(self):
        asset, epv = _inputs()
        scenario = _scenario()
        bindings = dict(scenario.assumption_bindings)
        original = bindings["normalized_tax_rate"]
        bindings["normalized_tax_rate"] = original.model_copy(
            update={"as_of": datetime(2026, 12, 23, tzinfo=timezone.utc)}
        )
        invalid = scenario.model_copy(update={"assumption_bindings": bindings})
        with self.assertRaisesRegex(ValueError, "information cutoff"):
            build_greenwald_valuation_scenarios(asset, epv, [invalid])

    def test_requires_dimensionless_rate_and_multiplier_units(self):
        values = _scenario().model_dump()
        values["assumption_bindings"]["normalized_tax_rate"]["unit"] = (
            "USD millions"
        )
        with self.assertRaisesRegex(ValidationError, "must use unit"):
            GreenwaldValuationScenario(**values)

    def test_requires_monetary_scenario_units_to_match(self):
        values = _scenario().model_dump()
        values["assumption_bindings"]["maintenance_capex_after_tax"]["unit"] = (
            "USD thousands"
        )
        with self.assertRaisesRegex(ValidationError, "must use unit"):
            GreenwaldValuationScenario(**values)

    def test_scenario_unit_must_match_asset_and_epv_baseline(self):
        asset, epv = _inputs()
        values = _scenario().model_dump()
        values["unit"] = "USD thousands"
        for field in (
            "maintenance_capex_after_tax",
            "net_debt",
            "reproduction_nav_adjustment",
        ):
            values["assumption_bindings"][field]["unit"] = "USD thousands"
        scenario = GreenwaldValuationScenario(**values)
        with self.assertRaisesRegex(ValueError, "scenario unit must match"):
            build_greenwald_valuation_scenarios(asset, epv, [scenario])

    def test_result_rejects_assumption_unit_tampering(self):
        asset, epv = _inputs()
        result = build_greenwald_valuation_scenarios(asset, epv, [_scenario()])[
            0
        ]
        payload = result.model_dump()
        payload["assumption_bindings"]["capitalization_rate"]["unit"] = (
            "USD millions"
        )
        with self.assertRaisesRegex(ValidationError, "must use unit"):
            type(result).model_validate(payload)

    def test_scenario_rejects_blank_name_and_rationale(self):
        for field_name in ("name", "rationale"):
            with self.subTest(field_name=field_name):
                with self.assertRaisesRegex(
                    ValidationError, "must not be blank"
                ):
                    _scenario(**{field_name: "  "})

    def test_scenario_rejects_blank_assumption_name(self):
        values = _scenario().model_dump()
        values["assumption_bindings"]["normalized_tax_rate"]["name"] = "  "
        with self.assertRaisesRegex(ValidationError, "name must not be blank"):
            GreenwaldValuationScenario.model_validate(values)

    def test_result_rejects_blank_and_duplicate_lineage(self):
        asset, epv = _inputs()
        result = build_greenwald_valuation_scenarios(asset, epv, [_scenario()])[
            0
        ]
        for field_name in ("evidence_ids", "assumption_names"):
            with self.subTest(field_name=field_name, invalid="blank"):
                payload = result.model_dump()
                payload[field_name] = list(payload[field_name]) + ["  "]
                with self.assertRaisesRegex(
                    ValidationError,
                    f"{field_name} must not contain blank values",
                ):
                    type(result).model_validate(payload)
            with self.subTest(field_name=field_name, invalid="duplicate"):
                payload = result.model_dump()
                payload[field_name] = list(payload[field_name]) + [
                    payload[field_name][0]
                ]
                with self.assertRaisesRegex(
                    ValidationError, f"{field_name} must be unique"
                ):
                    type(result).model_validate(payload)

    def test_result_rejects_blank_scenario_name(self):
        asset, epv = _inputs()
        result = build_greenwald_valuation_scenarios(asset, epv, [_scenario()])[
            0
        ]
        payload = result.model_dump()
        payload["scenario_name"] = "  "
        with self.assertRaisesRegex(
            ValidationError, "scenario_name must not be blank"
        ):
            type(result).model_validate(payload)

    def test_result_records_share_count_unit(self):
        asset, epv = _inputs()
        result = build_greenwald_valuation_scenarios(asset, epv, [_scenario()])[
            0
        ]
        self.assertEqual(result.diluted_shares_unit, "million shares")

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
