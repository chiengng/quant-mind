"""Tests for Greenwald franchise value comparison."""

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
    GreenwaldAssetValueInput,
)
from quantmind.knowledge.greenwald_franchise_value import (
    GreenwaldFranchiseValueAnalysis,
    build_greenwald_franchise_value_analysis,
)
from quantmind.knowledge.greenwald_valuation import (
    GreenwaldEarningsPowerBridge,
)


def _asset_value() -> GreenwaldAssetValueBridge:
    as_of = datetime(2026, 12, 20, tzinfo=timezone.utc)
    return GreenwaldAssetValueBridge(
        unit="USD millions",
        period="FY2025",
        diluted_shares_unit="million shares",
        valuation=AssetValuation(
            as_of=as_of,
            source=SourceRef(
                kind="manual", uri="research://reproduction-value"
            ),
            company="Example Co",
            valuation_basis="reproduction",
            business_viability="viable",
            unit="USD millions",
            period="FY2025",
            diluted_shares_unit="million shares",
            assets=[
                AssetValueLine(
                    name="Property and equipment",
                    reported_value=Decimal("100"),
                    adjusted_value=Decimal("135"),
                    adjustment_rationale="Replacement-cost estimate.",
                ),
                AssetValueLine(
                    name="Cash",
                    reported_value=Decimal("40"),
                    adjusted_value=Decimal("40"),
                ),
            ],
            total_liabilities=Decimal("60"),
            preferred_claims=Decimal("5"),
            diluted_shares=Decimal("10"),
        ),
        asset_inputs=[
            GreenwaldAssetValueInput(
                name="Property and equipment",
                reported_value=Decimal("100"),
                adjusted_value=Decimal("135"),
                adjustment_rationale="Replacement-cost estimate.",
                evidence_ids=["sec:ppe"],
                adjustment_assumption_name="replacement-cost-uplift",
            ),
            GreenwaldAssetValueInput(
                name="Cash",
                reported_value=Decimal("40"),
                adjusted_value=Decimal("40"),
                evidence_ids=["sec:cash"],
            ),
        ],
        evidence_ids=["sec:ppe", "sec:cash", "sec:liabilities"],
        assumption_names=["replacement-cost-uplift"],
        unresolved_comparison_ids=["comparison:assets"],
    )


def _earnings_power() -> GreenwaldEarningsPowerBridge:
    as_of = datetime(2026, 12, 20, tzinfo=timezone.utc)
    valuation = EarningsPowerValuation(
        as_of=as_of,
        source=SourceRef(kind="manual", uri="research://normalized-epv"),
        company="Example Co",
        reported_operating_earnings=Decimal("103"),
        normalized_tax_rate=Decimal("0.25"),
        maintenance_capex_after_tax=Decimal("15"),
        capitalization_rate=Decimal("0.10"),
        net_debt=Decimal("50"),
        diluted_shares=Decimal("10"),
    )
    return GreenwaldEarningsPowerBridge(
        metric_name="Operating earnings",
        period="FY2025",
        unit="USD millions",
        valuation=valuation,
        evidence_ids=["sec:operating-income"],
        assumption_names=[
            "tax",
            "maintenance",
            "cap-rate",
            "net-debt",
            "shares",
        ],
        unresolved_comparison_ids=["comparison:earnings"],
    )


class GreenwaldFranchiseValueTests(unittest.TestCase):
    def test_franchise_value_is_epv_less_reproduction_nav(self):
        analysis = build_greenwald_franchise_value_analysis(
            _asset_value(), _earnings_power()
        )
        self.assertEqual(analysis.reproduction_net_asset_value, Decimal("110"))
        self.assertEqual(analysis.reproduction_value_per_share, Decimal("11"))
        self.assertEqual(analysis.preferred_claims, Decimal("5"))
        self.assertEqual(analysis.diluted_shares_unit, "million shares")
        self.assertEqual(analysis.earnings_power_equity_value, Decimal("567.5"))
        self.assertEqual(
            analysis.earnings_power_value_per_share, Decimal("56.75")
        )
        self.assertEqual(analysis.franchise_value, Decimal("457.5"))
        self.assertEqual(analysis.franchise_value_per_share, Decimal("45.75"))
        self.assertEqual(
            analysis.unresolved_comparison_ids,
            ["comparison:assets", "comparison:earnings"],
        )
        restored = type(analysis).model_validate_json(
            analysis.model_dump_json()
        )
        self.assertEqual(restored, analysis)

    def test_serialized_result_rejects_blank_lineage_values(self):
        analysis = build_greenwald_franchise_value_analysis(
            _asset_value(), _earnings_power()
        )
        for field_name in (
            "evidence_ids",
            "assumption_names",
            "unresolved_comparison_ids",
        ):
            with self.subTest(field_name=field_name):
                payload = analysis.model_dump()
                payload[field_name] = list(payload[field_name]) + ["  "]
                with self.assertRaisesRegex(
                    ValueError, f"{field_name} must not contain blank values"
                ):
                    GreenwaldFranchiseValueAnalysis.model_validate(payload)

    def test_result_rejects_blank_company_and_period(self):
        analysis = build_greenwald_franchise_value_analysis(
            _asset_value(), _earnings_power()
        )
        for field_name in ("company", "period"):
            with self.subTest(field_name=field_name):
                payload = analysis.model_dump()
                payload[field_name] = "  "
                with self.assertRaisesRegex(
                    ValueError,
                    f"franchise valuation {field_name} must not be blank",
                ):
                    GreenwaldFranchiseValueAnalysis.model_validate(payload)

    def test_requires_reproduction_basis(self):
        asset = _asset_value()
        invalid = asset.model_copy(
            update={
                "valuation": asset.valuation.model_copy(
                    update={"valuation_basis": "liquidation"}
                )
            }
        )
        with self.assertRaisesRegex(ValueError, "reproduction asset basis"):
            build_greenwald_franchise_value_analysis(invalid, _earnings_power())

    def test_requires_viable_business(self):
        asset = _asset_value()
        invalid = asset.model_copy(
            update={
                "valuation": asset.valuation.model_copy(
                    update={"business_viability": "uncertain"}
                )
            }
        )
        with self.assertRaisesRegex(ValueError, "viable business"):
            build_greenwald_franchise_value_analysis(invalid, _earnings_power())

    def test_rejects_company_mismatch(self):
        epv = _earnings_power()
        invalid = epv.model_copy(
            update={
                "valuation": epv.valuation.model_copy(
                    update={"company": "Other"}
                )
            }
        )
        with self.assertRaisesRegex(ValueError, "company names must match"):
            build_greenwald_franchise_value_analysis(_asset_value(), invalid)

    def test_rejects_information_cutoff_mismatch(self):
        epv = _earnings_power()
        invalid = epv.model_copy(
            update={
                "valuation": epv.valuation.model_copy(
                    update={
                        "as_of": datetime(2026, 12, 21, tzinfo=timezone.utc)
                    }
                )
            }
        )
        with self.assertRaisesRegex(ValueError, "cutoffs must match"):
            build_greenwald_franchise_value_analysis(_asset_value(), invalid)

    def test_result_rejects_mismatched_diluted_share_unit(self):
        analysis = build_greenwald_franchise_value_analysis(
            _asset_value(), _earnings_power()
        )
        payload = analysis.model_dump()
        payload["diluted_shares_unit"] = "shares"
        with self.assertRaisesRegex(
            ValueError, "diluted_shares_unit must match"
        ):
            type(analysis).model_validate(payload)

    def test_rejects_asset_share_unit_mismatch(self):
        asset = _asset_value()
        invalid = asset.model_copy(
            update={
                "valuation": asset.valuation.model_copy(
                    update={"diluted_shares_unit": "shares"}
                )
            }
        )
        with self.assertRaisesRegex(ValueError, "share unit must match"):
            build_greenwald_franchise_value_analysis(invalid, _earnings_power())

    def test_rejects_mismatched_asset_reporting_period(self):
        asset = _asset_value()
        epv = _earnings_power().model_copy(update={"period": "FY2024"})
        with self.assertRaisesRegex(ValueError, "reporting periods must match"):
            build_greenwald_franchise_value_analysis(asset, epv)

    def test_rejects_unit_or_share_basis_mismatch(self):
        asset = _asset_value()
        epv = _earnings_power()
        with self.assertRaisesRegex(ValueError, "units must match"):
            build_greenwald_franchise_value_analysis(
                asset,
                epv.model_copy(update={"unit": "EUR millions"}),
            )
        invalid = epv.model_copy(
            update={
                "valuation": epv.valuation.model_copy(
                    update={"diluted_shares": Decimal("12")}
                )
            }
        )
        with self.assertRaisesRegex(ValueError, "diluted shares must match"):
            build_greenwald_franchise_value_analysis(asset, invalid)


if __name__ == "__main__":
    unittest.main()
