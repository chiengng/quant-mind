"""Tests for conservative criterion-level Greenwald validation aggregation."""

import unittest
from datetime import datetime, timezone
from decimal import Decimal

from quantmind.knowledge._base import SourceRef
from quantmind.knowledge.greenwald import (
    AssetValuation,
    AssetValueLine,
    EarningsPowerValuation,
    GreenwaldAccountingNormalization,
    GreenwaldAnalystAssumption,
    GreenwaldEvidenceReference,
)
from quantmind.knowledge.greenwald_asset_valuation import (
    GreenwaldAssetValueBridge,
)
from quantmind.knowledge.greenwald_evidence_comparison import (
    GreenwaldEvidenceComparison,
)
from quantmind.knowledge.greenwald_franchise_value import (
    GreenwaldFranchiseValueAnalysis,
)
from quantmind.knowledge.greenwald_scenarios import (
    GreenwaldValuationScenarioResult,
)
from quantmind.knowledge.greenwald_validation import (
    build_greenwald_validation_report,
)
from quantmind.knowledge.greenwald_valuation import (
    GreenwaldEarningsPowerBridge,
)
from quantmind.preprocess.sec_greenwald_readiness import (
    SecGreenwaldCriterionReadiness,
    SecGreenwaldReadinessReport,
)


def _readiness(
    *,
    evidence_count: int = 2,
    limitations: tuple[str, ...] = (),
    criterion: str = "earnings_power",
):
    criterion = SecGreenwaldCriterionReadiness(
        criterion=criterion,
        topics=(criterion,),
        status=(
            "no_indexed_evidence"
            if not evidence_count
            else "partial"
            if limitations
            else "evidence_available"
        ),
        evidence_count=evidence_count,
        candidate_count=0,
        required_sources=(),
        supporting_sources=(),
        limitations=limitations,
    )
    return SecGreenwaldReadinessReport(
        issuer_cik="0000000001",
        issuer_name="Example Co",
        criteria=(criterion,),
        coverage_snapshot_sha256=None,
        warnings=(),
    )


class GreenwaldValidationTests(unittest.TestCase):
    def _asset_bridge(self, cutoff):
        valuation = AssetValuation(
            as_of=cutoff,
            source=SourceRef(kind="manual", uri="research://validation-assets"),
            company="Example Co",
            period="FY2025",
            valuation_basis="reproduction",
            business_viability="viable",
            unit="USD millions",
            diluted_shares_unit="million shares",
            assets=[
                AssetValueLine(
                    name="Cash and equivalents",
                    reported_value=Decimal("100"),
                    adjusted_value=Decimal("100"),
                )
            ],
            total_liabilities=Decimal("0"),
            preferred_claims=Decimal("0"),
            diluted_shares=Decimal("10"),
        )
        return GreenwaldAssetValueBridge(
            unit="USD millions",
            period="FY2025",
            diluted_shares_unit="million shares",
            valuation=valuation,
            evidence_ids=["sec:assets"],
        )

    def _normalization(self):
        return GreenwaldAccountingNormalization(
            as_of=datetime(2026, 12, 24, tzinfo=timezone.utc),
            source={"kind": "manual", "uri": "research://validation"},
            company="Example Co",
            metrics=[
                {
                    "name": "Operating earnings",
                    "reported_value": Decimal("100"),
                    "unit": "USD millions",
                    "period": "FY2025",
                    "evidence_ids": ["sec:income"],
                    "selection_rationale": "Explicit analyst selection.",
                }
            ],
            evidence=[
                GreenwaldEvidenceReference(
                    evidence_id="sec:income",
                    relationship="supports",
                    interpretation="Reported operating income.",
                )
            ],
        )

    def test_blank_readiness_issuer_identity_is_rejected(self):
        readiness = _readiness()
        for issuer_cik, issuer_name, message in (
            ("  ", "Example Co", "readiness issuer CIK must not be blank"),
            ("0000000001", "  ", "readiness issuer name must not be blank"),
        ):
            invalid = SecGreenwaldReadinessReport(
                issuer_cik=issuer_cik,
                issuer_name=issuer_name,
                criteria=readiness.criteria,
                coverage_snapshot_sha256=None,
                warnings=(),
            )
            with self.subTest(message=message):
                with self.assertRaisesRegex(ValueError, message):
                    build_greenwald_validation_report(invalid)

    def test_available_sec_evidence_is_only_partially_supportive(self):
        report = build_greenwald_validation_report(
            _readiness(), normalization=self._normalization()
        )
        criterion = report.by_criterion("earnings_power")
        self.assertEqual(criterion.status, "partially_supported")
        self.assertIn("sec:income", criterion.evidence_ids)
        self.assertIn(
            "accounting_normalization", criterion.quantitative_artifacts
        )
        self.assertTrue(criterion.external_research_required)

    def test_missing_evidence_is_not_assessed_not_zero(self):
        report = build_greenwald_validation_report(_readiness(evidence_count=0))
        criterion = report.by_criterion("earnings_power")
        self.assertEqual(criterion.status, "not_assessed")
        self.assertEqual(criterion.evidence_ids, ())

    def test_readiness_limitations_prevent_overstatement(self):
        report = build_greenwald_validation_report(
            _readiness(limitations=("Annual filing archive incomplete.",)),
            normalization=self._normalization(),
        )
        self.assertEqual(
            report.by_criterion("earnings_power").status,
            "insufficient_evidence",
        )

    def test_conflict_linked_by_unresolved_id_is_explicit(self):
        normalization = self._normalization().model_copy(
            update={"unresolved_comparison_ids": ["sec:income::sec:amended"]}
        )
        comparison = GreenwaldEvidenceComparison(
            comparison_id="sec:income::sec:amended",
            metric_name="Operating income",
            unit="USD millions",
            left_evidence_id="sec:income",
            right_evidence_id="sec:amended",
            status="conflict",
            explanation="Same-period values differ.",
        )
        report = build_greenwald_validation_report(
            _readiness(), normalization=normalization, comparisons=[comparison]
        )
        criterion = report.by_criterion("earnings_power")
        self.assertEqual(criterion.status, "conflicted")
        self.assertEqual(
            criterion.unresolved_comparison_ids,
            ("sec:income::sec:amended",),
        )

    def test_duplicate_readiness_criteria_are_rejected(self):
        readiness = _readiness()
        duplicate = readiness.__class__(
            issuer_cik=readiness.issuer_cik,
            issuer_name=readiness.issuer_name,
            criteria=readiness.criteria + readiness.criteria,
            coverage_snapshot_sha256=readiness.coverage_snapshot_sha256,
            warnings=readiness.warnings,
        )
        with self.assertRaisesRegex(ValueError, "duplicate Greenwald criteria"):
            build_greenwald_validation_report(duplicate)

    def test_franchise_and_scenario_artifacts_support_franchise_review(self):
        cutoff = datetime(2026, 12, 24, tzinfo=timezone.utc)
        franchise = GreenwaldFranchiseValueAnalysis(
            company="Example Co",
            as_of=cutoff,
            period="FY2025",
            unit="USD millions",
            diluted_shares_unit="million shares",
            diluted_shares=Decimal("10"),
            preferred_claims=Decimal("0"),
            reproduction_net_asset_value=Decimal("100"),
            reproduction_value_per_share=Decimal("10"),
            earnings_power_equity_value=Decimal("200"),
            earnings_power_value_per_share=Decimal("20"),
            franchise_value=Decimal("100"),
            franchise_value_per_share=Decimal("10"),
            evidence_ids=["sec:assets", "sec:income"],
            assumption_names=["tax-rate"],
        )
        source = {"kind": "manual", "uri": "research://scenario"}
        bindings = {
            "normalized_earnings_multiplier": ("earnings-multiplier", "1"),
            "normalized_tax_rate": ("tax-rate", "0.25"),
            "maintenance_capex_after_tax": ("maintenance-capex", "5"),
            "capitalization_rate": ("cap-rate", "0.1"),
            "net_debt": ("net-debt", "10"),
            "reproduction_nav_adjustment": ("nav-adjustment", "0"),
        }
        assumptions = {
            key: GreenwaldAnalystAssumption(
                name=name,
                value=value,
                unit=(
                    "dimensionless"
                    if key
                    in {
                        "normalized_earnings_multiplier",
                        "normalized_tax_rate",
                        "capitalization_rate",
                    }
                    else "USD millions"
                ),
                rationale="Explicit scenario input.",
                as_of=cutoff,
                source=source,
            )
            for key, (name, value) in bindings.items()
        }
        scenario = GreenwaldValuationScenarioResult(
            company="Example Co",
            scenario_name="Base",
            as_of=cutoff,
            period="FY2025",
            unit="USD millions",
            diluted_shares_unit="million shares",
            diluted_shares=Decimal("10"),
            preferred_claims=Decimal("0"),
            base_normalized_operating_earnings=Decimal("100"),
            normalized_operating_earnings=Decimal("100"),
            sustainable_earnings=Decimal("70"),
            earnings_power_enterprise_value=Decimal("700"),
            earnings_power_equity_value=Decimal("690"),
            earnings_power_value_per_share=Decimal("69"),
            reproduction_net_asset_value=Decimal("100"),
            reproduction_value_per_share=Decimal("10"),
            franchise_value=Decimal("590"),
            franchise_value_per_share=Decimal("59"),
            evidence_ids=["sec:income"],
            assumption_names=[item.name for item in assumptions.values()],
            assumption_bindings=assumptions,
        )
        report = build_greenwald_validation_report(
            _readiness(criterion="franchise_quality"),
            asset_value=self._asset_bridge(cutoff),
            franchise_value=franchise,
            scenarios=[scenario],
        )
        criterion = report.by_criterion("franchise_quality")
        self.assertEqual(criterion.status, "partially_supported")
        self.assertEqual(
            criterion.quantitative_artifacts,
            ("franchise_value_analysis", "valuation_scenario_results"),
        )
        self.assertIn("sec:assets", criterion.evidence_ids)
        self.assertIn("earnings-multiplier", criterion.assumption_names)
        mismatched_period = scenario.model_copy(update={"period": "FY2024"})
        with self.assertRaisesRegex(ValueError, "reporting period"):
            build_greenwald_validation_report(
                _readiness(criterion="franchise_quality"),
                franchise_value=franchise,
                scenarios=[mismatched_period],
            )
        mismatched_shares = scenario.model_copy(
            update={"diluted_shares": Decimal("11")}
        )
        with self.assertRaisesRegex(ValueError, "diluted share counts"):
            build_greenwald_validation_report(
                _readiness(criterion="franchise_quality"),
                franchise_value=franchise,
                scenarios=[mismatched_shares],
            )
        mismatched_nav = scenario.model_copy(
            update={"reproduction_net_asset_value": Decimal("101")}
        )
        with self.assertRaisesRegex(ValueError, "scenario NAV"):
            build_greenwald_validation_report(
                _readiness(criterion="franchise_quality"),
                asset_value=self._asset_bridge(cutoff),
                franchise_value=franchise,
                scenarios=[mismatched_nav],
            )
        mismatched_claims = scenario.model_copy(
            update={"preferred_claims": Decimal("1")}
        )
        with self.assertRaisesRegex(ValueError, "preferred claims"):
            build_greenwald_validation_report(
                _readiness(criterion="franchise_quality"),
                franchise_value=franchise,
                scenarios=[mismatched_claims],
            )

    def test_franchise_cutoff_must_match_other_valuation_inputs(self):
        franchise = GreenwaldFranchiseValueAnalysis(
            company="Example Co",
            as_of=datetime(2026, 12, 23, tzinfo=timezone.utc),
            period="FY2025",
            unit="USD millions",
            diluted_shares_unit="million shares",
            diluted_shares=Decimal("10"),
            preferred_claims=Decimal("0"),
            reproduction_net_asset_value=Decimal("100"),
            reproduction_value_per_share=Decimal("10"),
            earnings_power_equity_value=Decimal("200"),
            earnings_power_value_per_share=Decimal("20"),
            franchise_value=Decimal("100"),
            franchise_value_per_share=Decimal("10"),
            evidence_ids=["sec:assets"],
        )
        with self.assertRaisesRegex(ValueError, "cutoff"):
            build_greenwald_validation_report(
                _readiness(),
                normalization=self._normalization(),
                franchise_value=franchise,
            )

    def test_epv_metric_must_be_attached_to_supplied_normalization(self):
        normalization = self._normalization()
        selected_metric = normalization.metrics[0].model_copy(
            update={"reported_value": Decimal("101")}
        )
        valuation = EarningsPowerValuation(
            as_of=normalization.as_of,
            source=normalization.source,
            company=normalization.company,
            reported_operating_earnings=Decimal("101"),
            adjustments=[],
            normalized_tax_rate=Decimal("0.25"),
            maintenance_capex_after_tax=Decimal("0"),
            capitalization_rate=Decimal("0.1"),
            net_debt=Decimal("0"),
            diluted_shares=Decimal("10"),
        )
        earnings_power = GreenwaldEarningsPowerBridge(
            metric_name=selected_metric.name,
            period=selected_metric.period,
            unit=selected_metric.unit,
            valuation=valuation,
            normalized_metric=selected_metric,
            evidence_ids=["sec:income"],
            assumption_names=["epv-inputs"],
        )
        with self.assertRaisesRegex(ValueError, "must match a metric"):
            build_greenwald_validation_report(
                _readiness(),
                normalization=normalization,
                earnings_power=earnings_power,
            )

    def test_company_mismatch_is_rejected(self):
        normalization = self._normalization().model_copy(
            update={"company": "Different Co"}
        )
        with self.assertRaisesRegex(ValueError, "does not match"):
            build_greenwald_validation_report(
                _readiness(), normalization=normalization
            )


if __name__ == "__main__":
    unittest.main()
