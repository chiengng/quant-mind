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
    GreenwaldAccountingAdjustment,
    GreenwaldAccountingNormalization,
    GreenwaldAnalystAssumption,
    GreenwaldAssessment,
    GreenwaldDerivedValue,
    GreenwaldEvidenceReference,
    GreenwaldExternalRequirement,
    GreenwaldNormalizedMetric,
    _share_count_unit,
)


def _provenance() -> dict:
    return {
        "as_of": datetime(2026, 12, 20, tzinfo=timezone.utc),
        "source": SourceRef(kind="manual", uri="research://valuation-case"),
    }


class GreenwaldValuationTests(unittest.TestCase):
    def test_core_evidence_and_assumption_fields_reject_whitespace(self):
        with self.assertRaisesRegex(
            ValidationError, "evidence_id must not be blank"
        ):
            GreenwaldEvidenceReference(
                evidence_id="  ",
                relationship="supports",
                interpretation="Valid.",
            )
        with self.assertRaisesRegex(
            ValidationError, "interpretation must not be blank"
        ):
            GreenwaldEvidenceReference(
                evidence_id="sec:fact",
                relationship="supports",
                interpretation="  ",
            )
        with self.assertRaisesRegex(ValidationError, "name must not be blank"):
            GreenwaldAnalystAssumption(
                name="  ",
                value="1",
                unit="ratio",
                rationale="Valid.",
                **_provenance(),
            )
        with self.assertRaisesRegex(ValidationError, "unit must not be blank"):
            GreenwaldAnalystAssumption(
                name="Tax",
                value="1",
                unit="  ",
                rationale="Valid.",
                **_provenance(),
            )

    def test_derived_values_reject_blank_lineage_and_period(self):
        values = {
            "name": "EBIT",
            "value": Decimal("10"),
            "unit": "USD millions",
            "formula": "reported value",
            "input_evidence_ids": ["sec:ebit"],
            "period": "FY2025",
        }
        for field_name in ("name", "unit", "formula", "period"):
            with self.subTest(field_name=field_name):
                with self.assertRaisesRegex(
                    ValidationError, f"{field_name} must not be blank"
                ):
                    GreenwaldDerivedValue(**{**values, field_name: "  "})
        with self.assertRaisesRegex(
            ValidationError, "input_evidence_ids must not contain blank"
        ):
            GreenwaldDerivedValue(**{**values, "input_evidence_ids": ["  "]})

    def test_external_requirements_reject_blank_text_and_evidence_ids(self):
        for field_name in ("description", "reason"):
            with self.subTest(field_name=field_name):
                values = {
                    "description": "Need evidence.",
                    "reason": "Missing proof.",
                }
                values[field_name] = "  "
                with self.assertRaisesRegex(
                    ValidationError, f"{field_name} must not be blank"
                ):
                    GreenwaldExternalRequirement(**values)
        with self.assertRaisesRegex(
            ValidationError, "evidence_ids must not contain blank"
        ):
            GreenwaldExternalRequirement(
                description="Need evidence.",
                reason="Missing proof.",
                evidence_ids=["  "],
            )

    def test_accounting_and_valuation_decimals_reject_non_finite_values(self):
        with self.assertRaisesRegex(ValidationError, "value must be finite"):
            GreenwaldDerivedValue(
                name="EBIT",
                value=Decimal("NaN"),
                unit="USD millions",
                formula="reported value",
                input_evidence_ids=["sec:ebit"],
            )

        with self.assertRaisesRegex(ValidationError, "amount must be finite"):
            GreenwaldAccountingAdjustment(
                description="Adjustment",
                amount=Decimal("Infinity"),
                unit="USD millions",
                period="FY2025",
                rationale="Explicitly sourced adjustment.",
                evidence_ids=["sec:expense"],
            )

        with self.assertRaisesRegex(
            ValidationError, "reported_value must be finite"
        ):
            GreenwaldNormalizedMetric(
                name="Operating earnings",
                reported_value=Decimal("NaN"),
                unit="USD millions",
                period="FY2025",
                evidence_ids=["sec:operating-income"],
                selection_rationale="Selected the filed annual statement.",
            )

        with self.assertRaisesRegex(ValidationError, "amount must be finite"):
            EarningsAdjustment(
                description="Adjustment",
                amount=Decimal("Infinity"),
                rationale="Explicitly documented.",
            )

        with self.assertRaisesRegex(
            ValidationError, "reported_operating_earnings must be finite"
        ):
            EarningsPowerValuation(
                **_provenance(),
                company="Example Co",
                reported_operating_earnings=Decimal("Infinity"),
                normalized_tax_rate=Decimal("0.25"),
                maintenance_capex_after_tax=Decimal("10"),
                capitalization_rate=Decimal("0.10"),
                net_debt=Decimal("0"),
                diluted_shares=Decimal("10"),
            )

        with self.assertRaises(ValidationError):
            AssetValueLine(
                name="Cash",
                reported_value=Decimal("Infinity"),
                adjusted_value=Decimal("Infinity"),
            )

        with self.assertRaisesRegex(
            ValidationError, "total_liabilities must be finite"
        ):
            AssetValuation(
                **_provenance(),
                company="Example Co",
                period="FY2025",
                valuation_basis="liquidation",
                business_viability="viable",
                unit="USD millions",
                diluted_shares_unit="million shares",
                assets=[
                    AssetValueLine(
                        name="Cash",
                        reported_value=Decimal("10"),
                        adjusted_value=Decimal("10"),
                    )
                ],
                total_liabilities=Decimal("Infinity"),
                diluted_shares=Decimal("1"),
            )

    def test_asset_and_earnings_valuations_reject_blank_company(self):
        asset_values = {
            **_provenance(),
            "company": "  ",
            "period": "FY2025",
            "valuation_basis": "reproduction",
            "business_viability": "viable",
            "unit": "USD millions",
            "diluted_shares_unit": "million shares",
            "assets": [
                AssetValueLine(
                    name="Cash",
                    reported_value=Decimal("10"),
                    adjusted_value=Decimal("10"),
                )
            ],
            "total_liabilities": Decimal("0"),
            "diluted_shares": Decimal("1"),
        }
        with self.assertRaisesRegex(
            ValidationError, "asset valuation company must not be blank"
        ):
            AssetValuation(**asset_values)

        epv_values = {
            **_provenance(),
            "company": "  ",
            "reported_operating_earnings": Decimal("10"),
            "normalized_tax_rate": Decimal("0.25"),
            "maintenance_capex_after_tax": Decimal("1"),
            "capitalization_rate": Decimal("0.10"),
            "net_debt": Decimal("0"),
            "diluted_shares": Decimal("1"),
        }
        with self.assertRaisesRegex(
            ValidationError, "earnings-power company must not be blank"
        ):
            EarningsPowerValuation(**epv_values)

    def test_asset_value_uses_explicit_adjustments_and_round_trips(self):
        value = AssetValuation(
            **_provenance(),
            company="Example Co",
            period="FY2025",
            valuation_basis="reproduction",
            business_viability="viable",
            unit="USD millions",
            diluted_shares_unit="million shares",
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
                period="FY2025",
                valuation_basis="liquidation",
                business_viability="non_viable",
                unit="USD millions",
                diluted_shares_unit="million shares",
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

    def test_asset_valuation_rejects_mismatched_share_scale(self):
        with self.assertRaisesRegex(
            ValidationError, "diluted_shares_unit must be"
        ):
            AssetValuation(
                **_provenance(),
                company="Example Co",
                period="FY2025",
                valuation_basis="liquidation",
                business_viability="non_viable",
                unit="USD millions",
                diluted_shares_unit="shares",
                assets=[
                    AssetValueLine(
                        name="Cash",
                        reported_value=Decimal("10"),
                        adjusted_value=Decimal("10"),
                    )
                ],
                total_liabilities=Decimal("0"),
                diluted_shares=Decimal("10"),
            )

    def test_share_count_unit_rejects_unsupported_monetary_unit(self):
        self.assertEqual(_share_count_unit("USD"), "shares")
        self.assertEqual(_share_count_unit("USD millions"), "million shares")
        with self.assertRaisesRegex(ValueError, "three-letter currency code"):
            _share_count_unit("USD k")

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


class GreenwaldAssessmentTests(unittest.TestCase):
    def _provenance(self) -> dict:
        return _provenance()

    def test_assessment_keeps_evidence_assumptions_and_calculations_separate(
        self,
    ):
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
                    reason=(
                        "SEC capex disclosure does not separate maintenance and growth."
                    ),
                )
            ],
        )
        restored = GreenwaldAssessment.model_validate_json(
            assessment.model_dump_json()
        )
        self.assertEqual(restored, assessment)
        self.assertEqual(restored.status, "supported")
        self.assertEqual(restored.derived_values[0].value, Decimal("105"))

    def test_assessment_rejects_duplicate_assumptions_and_blank_limitations(
        self,
    ):
        evidence = [
            GreenwaldEvidenceReference(
                evidence_id="sec:income",
                relationship="supports",
                interpretation="Reported income.",
            )
        ]
        assumption = GreenwaldAnalystAssumption(
            name="tax-rate",
            value="0.25",
            unit="ratio",
            rationale="Explicit analyst estimate.",
            **_provenance(),
        )
        with self.assertRaisesRegex(
            ValidationError, "assessment assumption names must be unique"
        ):
            GreenwaldAssessment(
                **self._provenance(),
                company="Example Co",
                criterion="earnings_power",
                status="supported",
                summary="Evidence-backed earnings assessment.",
                evidence=evidence,
                assumptions=[assumption, assumption],
            )
        with self.assertRaisesRegex(
            ValidationError,
            "assessment limitations must not contain blank values",
        ):
            GreenwaldAssessment(
                **self._provenance(),
                company="Example Co",
                criterion="earnings_power",
                status="supported",
                summary="Evidence-backed earnings assessment.",
                evidence=evidence,
                limitations=["  "],
            )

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

    def test_derived_values_do_not_override_contradictory_evidence(self):
        with self.assertRaisesRegex(
            ValidationError, "supported assessments require supporting evidence"
        ):
            GreenwaldAssessment(
                **self._provenance(),
                company="Example Co",
                criterion="earnings_power",
                status="supported",
                summary="A calculation cannot turn contradictory evidence into support.",
                evidence=[
                    GreenwaldEvidenceReference(
                        evidence_id="sec:conflicting-income",
                        relationship="contradicts",
                        interpretation="The selected amount is contradicted.",
                    )
                ],
                derived_values=[
                    GreenwaldDerivedValue(
                        name="Normalized earnings",
                        value=Decimal("10"),
                        unit="USD millions",
                        formula="reported earnings plus adjustments",
                        input_evidence_ids=["sec:conflicting-income"],
                    )
                ],
            )

        with self.assertRaisesRegex(
            ValidationError,
            "contradicted assessments require contradicting evidence",
        ):
            GreenwaldAssessment(
                **self._provenance(),
                company="Example Co",
                criterion="earnings_power",
                status="contradicted",
                summary="A calculation alone does not establish contradiction.",
                evidence=[
                    GreenwaldEvidenceReference(
                        evidence_id="sec:reported-income",
                        relationship="supports",
                        interpretation="The reported amount is supported.",
                    )
                ],
                derived_values=[
                    GreenwaldDerivedValue(
                        name="Normalized earnings",
                        value=Decimal("10"),
                        unit="USD millions",
                        formula="reported earnings plus adjustments",
                        input_evidence_ids=["sec:reported-income"],
                    )
                ],
            )

    def test_provided_requirement_requires_supporting_evidence(self):
        for relationship in ("contradicts", "context"):
            with self.subTest(relationship=relationship):
                with self.assertRaisesRegex(
                    ValidationError,
                    "provided external requirements require supporting evidence",
                ):
                    GreenwaldAssessment(
                        **self._provenance(),
                        company="Example Co",
                        criterion="asset_value",
                        status="incomplete",
                        summary="The external requirement is not yet resolved.",
                        evidence=[
                            GreenwaldEvidenceReference(
                                evidence_id="research:asset-condition",
                                relationship=relationship,
                                interpretation="This source does not establish completion.",
                            )
                        ],
                        external_requirements=[
                            GreenwaldExternalRequirement(
                                description="Confirm asset condition.",
                                reason="A condition report is needed.",
                                status="provided",
                                evidence_ids=["research:asset-condition"],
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


class GreenwaldAccountingNormalizationTests(unittest.TestCase):
    def test_adjustment_rejects_blank_fields_and_lineage(self):
        base = {
            "description": "Adjustment",
            "amount": Decimal("1"),
            "unit": "USD millions",
            "period": "FY2025",
            "rationale": "Explicit adjustment.",
            "evidence_ids": ["sec:adjustment"],
        }
        cases = [
            ("description", "  ", "adjustment description must not be blank"),
            ("unit", "  ", "adjustment unit must not be blank"),
            ("period", "  ", "adjustment period must not be blank"),
            ("rationale", "  ", "adjustment rationale must not be blank"),
            (
                "evidence_ids",
                ["  "],
                "adjustment evidence_ids must not contain blank values",
            ),
            (
                "assumption_names",
                ["  "],
                "adjustment assumption_names must not contain blank values",
            ),
        ]
        for field_name, value, message in cases:
            with self.subTest(field_name=field_name):
                with self.assertRaisesRegex(ValidationError, message):
                    GreenwaldAccountingAdjustment(**{**base, field_name: value})

    def test_normalized_metric_rejects_blank_identity_and_lineage(self):
        base = {
            "name": "Operating earnings",
            "reported_value": Decimal("100"),
            "unit": "USD millions",
            "period": "FY2025",
            "evidence_ids": ["sec:operating-income"],
            "selection_rationale": "Selected filed annual statement.",
        }
        cases = [
            ("name", "  ", "normalized metric name must not be blank"),
            ("unit", "  ", "normalized metric unit must not be blank"),
            ("period", "  ", "normalized metric period must not be blank"),
            (
                "selection_rationale",
                "  ",
                "normalized metric selection_rationale must not be blank",
            ),
            (
                "evidence_ids",
                ["  "],
                "metric evidence_ids must not contain blank values",
            ),
            (
                "evidence_ids",
                ["sec:operating-income", "sec:operating-income"],
                "metric evidence_ids must be unique",
            ),
        ]
        for field_name, value, message in cases:
            with self.subTest(field_name=field_name, value=value):
                with self.assertRaisesRegex(ValidationError, message):
                    GreenwaldNormalizedMetric(**{**base, field_name: value})

    def test_normalization_rejects_blank_company_and_unresolved_ids(self):
        evidence = [
            GreenwaldEvidenceReference(
                evidence_id="sec:operating-income",
                relationship="supports",
                interpretation="Reported operating income.",
            )
        ]
        metric = [
            GreenwaldNormalizedMetric(
                name="Operating earnings",
                reported_value=Decimal("100"),
                unit="USD millions",
                period="FY2025",
                evidence_ids=["sec:operating-income"],
                selection_rationale="Selected filed annual statement.",
            )
        ]
        for company, unresolved in (
            ("  ", []),
            ("Example Co", ["  "]),
        ):
            with self.subTest(company=company, unresolved=unresolved):
                with self.assertRaisesRegex(
                    ValidationError,
                    "normalization company must not be blank"
                    if not company.strip()
                    else "unresolved_comparison_ids must not contain blank values",
                ):
                    GreenwaldAccountingNormalization(
                        **_provenance(),
                        company=company,
                        evidence=evidence,
                        metrics=metric,
                        unresolved_comparison_ids=unresolved,
                    )

    def test_normalized_metric_keeps_reported_value_and_adjustments_separate(
        self,
    ):
        normalization = GreenwaldAccountingNormalization(
            **_provenance(),
            company="Example Co",
            evidence=[
                GreenwaldEvidenceReference(
                    evidence_id="sec:operating-income",
                    relationship="supports",
                    interpretation="Reported FY2025 operating income.",
                ),
                GreenwaldEvidenceReference(
                    evidence_id="sec:restructuring-charge",
                    relationship="context",
                    interpretation="Disclosed restructuring charge.",
                ),
            ],
            assumptions=[
                GreenwaldAnalystAssumption(
                    name="Cyclical margin adjustment",
                    value="5",
                    unit="USD millions",
                    rationale="Through-cycle analyst estimate.",
                    as_of=datetime(2026, 12, 20, tzinfo=timezone.utc),
                    source=SourceRef(
                        kind="manual", uri="research://cycle-adjustment"
                    ),
                )
            ],
            metrics=[
                GreenwaldNormalizedMetric(
                    name="Operating earnings",
                    reported_value=Decimal("100"),
                    unit="USD millions",
                    period="FY2025",
                    evidence_ids=["sec:operating-income"],
                    selection_rationale="Selected the issuer's filed annual statement.",
                    adjustments=[
                        GreenwaldAccountingAdjustment(
                            description="Remove non-recurring restructuring charge",
                            amount=Decimal("8"),
                            unit="USD millions",
                            period="FY2025",
                            rationale="Disclosed as a separate restructuring charge.",
                            evidence_ids=["sec:restructuring-charge"],
                        ),
                        GreenwaldAccountingAdjustment(
                            description="Normalize cyclical margin",
                            amount=Decimal("-5"),
                            unit="USD millions",
                            period="FY2025",
                            rationale="Analyst through-cycle adjustment.",
                            assumption_names=["Cyclical margin adjustment"],
                        ),
                    ],
                )
            ],
            unresolved_comparison_ids=["comparison:duplicate-operating-income"],
        )
        metric = normalization.metrics[0]
        self.assertEqual(metric.reported_value, Decimal("100"))
        self.assertEqual(metric.normalized_value, Decimal("103"))
        restored = GreenwaldAccountingNormalization.model_validate_json(
            normalization.model_dump_json()
        )
        self.assertEqual(restored, normalization)

    def test_normalized_metric_requires_supporting_evidence(self):
        with self.assertRaisesRegex(
            ValidationError, "requires at least one supporting evidence"
        ):
            GreenwaldAccountingNormalization(
                **_provenance(),
                company="Example Co",
                evidence=[
                    GreenwaldEvidenceReference(
                        evidence_id="sec:wrong-period",
                        relationship="contradicts",
                        interpretation="Conflicting period candidate.",
                    )
                ],
                metrics=[
                    GreenwaldNormalizedMetric(
                        name="Operating earnings",
                        reported_value=Decimal("100"),
                        unit="USD millions",
                        period="FY2025",
                        evidence_ids=["sec:wrong-period"],
                        selection_rationale="Selected metric.",
                    )
                ],
            )

    def test_normalization_rejects_assumption_cutoff_mismatch(self):
        with self.assertRaisesRegex(
            ValueError, "must match normalization cutoff"
        ):
            GreenwaldAccountingNormalization(
                **_provenance(),
                company="Example Co",
                evidence=[
                    GreenwaldEvidenceReference(
                        evidence_id="sec:operating-income",
                        relationship="supports",
                        interpretation="Reported FY2025 operating income.",
                    )
                ],
                assumptions=[
                    GreenwaldAnalystAssumption(
                        name="Tax normalization",
                        value="0.25",
                        unit="ratio",
                        rationale="Through-cycle analyst estimate.",
                        as_of=datetime(2026, 12, 19, tzinfo=timezone.utc),
                        source=SourceRef(
                            kind="manual", uri="research://tax-normalization"
                        ),
                    )
                ],
                metrics=[
                    GreenwaldNormalizedMetric(
                        name="Operating earnings",
                        reported_value=Decimal("100"),
                        unit="USD millions",
                        period="FY2025",
                        evidence_ids=["sec:operating-income"],
                        selection_rationale="Selected the filed annual statement.",
                    )
                ],
            )

    def test_adjustment_requires_evidence_or_assumption_provenance(self):
        with self.assertRaises(ValidationError):
            GreenwaldAccountingAdjustment(
                description="Untraceable adjustment",
                amount=Decimal("10"),
                rationale="No supporting material.",
            )

    def test_normalization_rejects_unattached_adjustment_evidence(self):
        with self.assertRaises(ValidationError):
            GreenwaldAccountingNormalization(
                **_provenance(),
                company="Example Co",
                evidence=[
                    GreenwaldEvidenceReference(
                        evidence_id="sec:operating-income",
                        relationship="supports",
                        interpretation="Reported operating income.",
                    )
                ],
                metrics=[
                    GreenwaldNormalizedMetric(
                        name="Operating earnings",
                        reported_value=Decimal("100"),
                        unit="USD millions",
                        period="FY2025",
                        evidence_ids=["sec:operating-income"],
                        selection_rationale="Selected filed annual statement.",
                        adjustments=[
                            GreenwaldAccountingAdjustment(
                                description="Unsupported adjustment",
                                amount=Decimal("10"),
                                unit="USD millions",
                                period="FY2025",
                                rationale="Missing supporting evidence.",
                                evidence_ids=["missing:evidence"],
                            )
                        ],
                    )
                ],
            )

    def test_adjustment_assumption_unit_must_match_adjustment(self):
        with self.assertRaisesRegex(ValidationError, "must use unit"):
            GreenwaldAccountingNormalization(
                **_provenance(),
                company="Example Co",
                evidence=[
                    GreenwaldEvidenceReference(
                        evidence_id="sec:operating-income",
                        relationship="supports",
                        interpretation="Reported operating income.",
                    )
                ],
                assumptions=[
                    GreenwaldAnalystAssumption(
                        name="Cyclical margin adjustment",
                        value="5",
                        unit="USD thousands",
                        rationale="Through-cycle analyst estimate.",
                        as_of=datetime(2026, 12, 20, tzinfo=timezone.utc),
                        source=SourceRef(
                            kind="manual", uri="research://cycle-adjustment"
                        ),
                    )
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
                                description="Normalize cyclical margin",
                                amount=Decimal("-5"),
                                unit="USD millions",
                                period="FY2025",
                                rationale="Analyst through-cycle adjustment.",
                                assumption_names=["Cyclical margin adjustment"],
                            )
                        ],
                    )
                ],
            )

    def test_adjustment_must_match_metric_unit_and_period(self):
        with self.assertRaises(ValidationError):
            GreenwaldAccountingNormalization(
                **_provenance(),
                company="Example Co",
                evidence=[
                    GreenwaldEvidenceReference(
                        evidence_id="sec:operating-income",
                        relationship="supports",
                        interpretation="Reported operating income.",
                    )
                ],
                metrics=[
                    GreenwaldNormalizedMetric(
                        name="Operating earnings",
                        reported_value=Decimal("100"),
                        unit="USD millions",
                        period="FY2025",
                        evidence_ids=["sec:operating-income"],
                        selection_rationale="Selected filed annual statement.",
                        adjustments=[
                            GreenwaldAccountingAdjustment(
                                description="Misaligned adjustment",
                                amount=Decimal("10"),
                                unit="USD",
                                period="FY2024",
                                rationale="Wrong unit and period.",
                                evidence_ids=["sec:operating-income"],
                            )
                        ],
                    )
                ],
            )


if __name__ == "__main__":
    unittest.main()
