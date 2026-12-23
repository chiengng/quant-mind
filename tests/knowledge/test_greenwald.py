"""Tests for Greenwald asset and earnings-power valuation models."""

import unittest
from datetime import datetime, timezone
from decimal import Decimal

from pydantic import ValidationError

from quantmind.knowledge._base import SourceRef
from quantmind.knowledge.greenwald import (
    AssetValuation,
    AssetValueLine,
    EarningsAdjustment,
    EarningsPowerValuation,
    GreenwaldAnalystAssumption,
    GreenwaldAssessment,
    GreenwaldDerivedValue,
    GreenwaldEvidenceReference,
    GreenwaldExternalRequirement,
)


def _provenance() -> dict:
    return {
        "as_of": datetime(2026, 12, 20, tzinfo=timezone.utc),
        "source": SourceRef(kind="manual", uri="research://valuation-case"),
    }


class GreenwaldValuationTests(unittest.TestCase):
    def test_asset_value_uses_explicit_adjustments_and_round_trips(self):
        value = AssetValuation(
            **_provenance(),
            company="Example Co",
            valuation_basis="reproduction",
            business_viability="viable",
            assets=[
                AssetValueLine(
                    name="Property and equipment",
                    reported_value=Decimal("100"),
                    adjusted_value=Decimal("135"),
                    adjustment_rationale="Analyst replacement-cost estimate.",
                ),
                AssetValueLine(
                    name="Working capital",
                    reported_value=Decimal("40"),
                    adjusted_value=Decimal("40"),
                ),
            ],
            total_liabilities=Decimal("60"),
            preferred_claims=Decimal("5"),
            diluted_shares=Decimal("10"),
        )
        self.assertEqual(value.adjusted_asset_value, Decimal("175"))
        self.assertEqual(value.net_asset_value, Decimal("110"))
        self.assertEqual(value.value_per_share, Decimal("11"))
        self.assertEqual(
            AssetValuation.model_validate_json(value.model_dump_json()),
            value,
        )

    def test_asset_adjustment_requires_rationale(self):
        with self.assertRaises(ValidationError):
            AssetValueLine(
                name="Inventory",
                reported_value=Decimal("20"),
                adjusted_value=Decimal("12"),
            )

    def test_asset_valuation_rejects_zero_shares(self):
        with self.assertRaises(ValidationError):
            AssetValuation(
                **_provenance(),
                company="Example Co",
                valuation_basis="liquidation",
                business_viability="non_viable",
                assets=[
                    AssetValueLine(
                        name="Cash",
                        reported_value=Decimal("10"),
                        adjusted_value=Decimal("10"),
                    )
                ],
                total_liabilities=Decimal("0"),
                diluted_shares=Decimal("0"),
            )

    def test_epv_normalizes_earnings_and_deducts_maintenance_capex(self):
        value = EarningsPowerValuation(
            **_provenance(),
            company="Example Co",
            reported_operating_earnings=Decimal("100"),
            adjustments=[
                EarningsAdjustment(
                    description="Remove one-time litigation expense",
                    amount=Decimal("10"),
                    rationale="Non-recurring expense supported by filing note.",
                ),
                EarningsAdjustment(
                    description="Normalize cyclical margin",
                    amount=Decimal("-5"),
                    rationale="Use through-cycle margin assumption.",
                ),
            ],
            normalized_tax_rate=Decimal("0.25"),
            maintenance_capex_after_tax=Decimal("15"),
            capitalization_rate=Decimal("0.10"),
            net_debt=Decimal("50"),
            diluted_shares=Decimal("10"),
        )
        self.assertEqual(value.normalized_operating_earnings, Decimal("105"))
        self.assertEqual(value.normalized_after_tax_earnings, Decimal("78.75"))
        self.assertEqual(value.sustainable_earnings, Decimal("63.75"))
        self.assertEqual(value.enterprise_value, Decimal("637.5"))
        self.assertEqual(value.equity_value, Decimal("587.5"))
        self.assertEqual(value.value_per_share, Decimal("58.75"))
        self.assertEqual(
            EarningsPowerValuation.model_validate_json(value.model_dump_json()),
            value,
        )

    def test_epv_rejects_invalid_tax_and_capitalization_rates(self):
        for field, invalid in (
            ("normalized_tax_rate", Decimal("1.1")),
            ("capitalization_rate", Decimal("0")),
        ):
            with self.subTest(field=field):
                with self.assertRaises(ValidationError):
                    EarningsPowerValuation(
                        **_provenance(),
                        company="Example Co",
                        reported_operating_earnings=Decimal("100"),
                        normalized_tax_rate=(
                            invalid
                            if field == "normalized_tax_rate"
                            else Decimal("0.25")
                        ),
                        maintenance_capex_after_tax=Decimal("10"),
                        capitalization_rate=(
                            invalid
                            if field == "capitalization_rate"
                            else Decimal("0.10")
                        ),
                        net_debt=Decimal("0"),
                        diluted_shares=Decimal("10"),
                    )


if __name__ == "__main__":
    unittest.main()


class GreenwaldAssessmentTests(unittest.TestCase):
    def _provenance(self) -> dict:
        return _provenance()

    def test_assessment_keeps_evidence_assumptions_and_calculations_separate(self):
        assessment = GreenwaldAssessment(
            **self._provenance(),
            company="Example Co",
            criterion="earnings_power",
            status="supported",
            summary="Historical operating earnings support the starting point.",
            evidence=[
                GreenwaldEvidenceReference(
                    evidence_id="companyfacts:operating-income",
                    relationship="supports",
                    interpretation="Reported operating income for FY2025.",
                )
            ],
            derived_values=[
                GreenwaldDerivedValue(
                    name="Normalized operating earnings",
                    value=Decimal("105"),
                    unit="USD millions",
                    formula="reported operating earnings + adjustments",
                    input_evidence_ids=["companyfacts:operating-income"],
                    period="FY2025",
                )
            ],
            assumptions=[
                GreenwaldAnalystAssumption(
                    name="Normalized tax rate",
                    value="0.24",
                    unit="ratio",
                    rationale="Through-cycle analyst estimate.",
                    as_of=datetime(2026, 12, 20, tzinfo=timezone.utc),
                    source=SourceRef(
                        kind="manual", uri="research://tax-assumption"
                    ),
                )
            ],
            external_requirements=[
                GreenwaldExternalRequirement(
                    description="Validate maintenance capital expenditure.",
                    reason="SEC capex disclosure does not separate maintenance and growth.",
                )
            ],
        )
        restored = GreenwaldAssessment.model_validate_json(
            assessment.model_dump_json()
        )
        self.assertEqual(restored, assessment)
        self.assertEqual(restored.status, "supported")
        self.assertEqual(restored.derived_values[0].value, Decimal("105"))

    def test_supported_assessment_requires_evidence(self):
        with self.assertRaises(ValidationError):
            GreenwaldAssessment(
                **self._provenance(),
                company="Example Co",
                criterion="franchise_quality",
                status="supported",
                summary="Unsupported conclusion.",
            )

    def test_derived_value_must_reference_attached_evidence(self):
        with self.assertRaises(ValidationError):
            GreenwaldAssessment(
                **self._provenance(),
                company="Example Co",
                criterion="earnings_power",
                status="supported",
                summary="Calculated from an unattached record.",
                derived_values=[
                    GreenwaldDerivedValue(
                        name="Normalized earnings",
                        value=Decimal("10"),
                        unit="USD",
                        formula="reported earnings + adjustments",
                        input_evidence_ids=["missing-evidence"],
                    )
                ],
            )

    def test_provided_external_requirement_requires_evidence(self):
        with self.assertRaises(ValidationError):
            GreenwaldExternalRequirement(
                description="Confirm asset condition.",
                reason="Filing disclosures cannot establish condition.",
                status="provided",
            )


class GreenwaldAssessmentTests(unittest.TestCase):
    def _provenance(self) -> dict:
        return _provenance()

    def test_assessment_keeps_evidence_assumptions_and_calculations_separate(self):
        assessment = GreenwaldAssessment(
            **self._provenance(),
            company="Example Co",
            criterion="earnings_power",
            status="supported",
            summary="Historical operating earnings support the starting point.",
            evidence=[
                GreenwaldEvidenceReference(
                    evidence_id="companyfacts:operating-income",
                    relationship="supports",
                    interpretation="Reported operating income for FY2025.",
                )
            ],
            derived_values=[
                GreenwaldDerivedValue(
                    name="Normalized operating earnings",
                    value=Decimal("105"),
                    unit="USD millions",
                    formula="reported operating earnings + adjustments",
                    input_evidence_ids=["companyfacts:operating-income"],
                    period="FY2025",
                )
            ],
            assumptions=[
                GreenwaldAnalystAssumption(
                    name="Normalized tax rate",
                    value="0.24",
                    unit="ratio",
                    rationale="Through-cycle analyst estimate.",
                    as_of=datetime(2026, 12, 20, tzinfo=timezone.utc),
                    source=SourceRef(
                        kind="manual", uri="research://tax-assumption"
                    ),
                )
            ],
            external_requirements=[
                GreenwaldExternalRequirement(
                    description="Validate maintenance capital expenditure.",
                    reason="SEC capex disclosure does not separate maintenance and growth.",
                )
            ],
        )
        restored = GreenwaldAssessment.model_validate_json(
            assessment.model_dump_json()
        )
        self.assertEqual(restored, assessment)
        self.assertEqual(restored.status, "supported")
        self.assertEqual(restored.derived_values[0].value, Decimal("105"))

    def test_supported_assessment_requires_evidence(self):
        with self.assertRaises(ValidationError):
            GreenwaldAssessment(
                **self._provenance(),
                company="Example Co",
                criterion="franchise_quality",
                status="supported",
                summary="Unsupported conclusion.",
            )

    def test_derived_value_must_reference_attached_evidence(self):
        with self.assertRaises(ValidationError):
            GreenwaldAssessment(
                **self._provenance(),
                company="Example Co",
                criterion="earnings_power",
                status="supported",
                summary="Calculated from an unattached record.",
                derived_values=[
                    GreenwaldDerivedValue(
                        name="Normalized earnings",
                        value=Decimal("10"),
                        unit="USD",
                        formula="reported earnings + adjustments",
                        input_evidence_ids=["missing-evidence"],
                    )
                ],
            )

    def test_provided_external_requirement_requires_evidence(self):
        with self.assertRaises(ValidationError):
            GreenwaldExternalRequirement(
                description="Confirm asset condition.",
                reason="Filing disclosures cannot establish condition.",
                status="provided",
            )
