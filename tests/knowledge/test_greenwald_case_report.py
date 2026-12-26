"""Tests for deterministic, provenance-linked Greenwald case reports."""

import unittest
from datetime import date, datetime, timezone
from decimal import Decimal

from quantmind.knowledge import (
    GreenwaldCaseArtifactReference,
    GreenwaldCaseBundleArchive,
    GreenwaldCaseBundleArtifact,
    GreenwaldCaseIssue,
    GreenwaldCaseMarketObservation,
    GreenwaldCaseSourceFamily,
    GreenwaldEvidenceReference,
    GreenwaldResearchCase,
    SourceRef,
)
from quantmind.knowledge.greenwald_case_report import (
    render_greenwald_case_report,
)
from quantmind.knowledge.greenwald_evidence_comparison import (
    GreenwaldEvidenceComparison,
)
from quantmind.knowledge.greenwald_validation import (
    GreenwaldCriterionValidation,
    GreenwaldValidationReport,
)


def _archive() -> GreenwaldCaseBundleArchive:
    evidence = (
        GreenwaldEvidenceReference(
            evidence_id="evidence:cash:2025",
            relationship="supports",
            interpretation="Cash as reported in the FY2025 filing.",
        ),
        GreenwaldEvidenceReference(
            evidence_id="evidence:cash:2024",
            relationship="context",
            interpretation="Prior-period cash observation.",
        ),
    )
    assumption = {
        "name": "normalized-maintenance-capex",
        "value": "125.0",
        "unit": "USD millions",
        "rationale": "Analyst-provided maintenance estimate pending review.",
        "as_of": datetime(2026, 1, 6, tzinfo=timezone.utc),
        "source": SourceRef(kind="manual", uri="research://assumptions/capex"),
    }
    comparison = GreenwaldEvidenceComparison(
        comparison_id="cash-period-change",
        metric_name="Cash and equivalents",
        unit="USD millions",
        left_evidence_id="evidence:cash:2025",
        right_evidence_id="evidence:cash:2024",
        status="period_change",
        value_delta=Decimal("1.2300"),
        explanation="Different fiscal periods; not an accounting conflict.",
    )
    artifact = GreenwaldCaseBundleArtifact.from_model(
        artifact_type="evidence_comparison",
        artifact_id="comparison:cash-period-change",
        payload=comparison,
    )
    reference = GreenwaldCaseArtifactReference(
        artifact_type="evidence_comparison",
        artifact_id=artifact.artifact_id,
        content_sha256=artifact.content_sha256,
        issuer_cik="0000000123",
        information_cutoff=date(2025, 12, 31),
        reporting_period="FY2025",
        currency="USD",
        unit="USD millions",
        share_unit="million shares",
    )
    case = GreenwaldResearchCase(
        schema_version="1.1",
        case_id="example-co-fy2025",
        created_at=datetime(2026, 1, 6, tzinfo=timezone.utc),
        issuer_cik="0000000123",
        issuer_name="Example Co",
        information_cutoff=date(2025, 12, 31),
        valuation_date=date(2026, 1, 6),
        reporting_period="FY2025",
        period_type="fiscal_year",
        currency="USD",
        monetary_unit="USD millions",
        share_unit="million shares",
        source_snapshot_sha256="a" * 64,
        source_manifest_sha256="b" * 64,
        source_families=(
            GreenwaldCaseSourceFamily(
                source_family="company_facts",
                status="collected",
                records_collected=0,
                forms=("10-K",),
                source_hashes=("d" * 64,),
                source_urls=(
                    "https://data.sec.gov/api/xbrl/companyfacts/CIK0000000123.json",
                ),
                warnings=(
                    "Company facts returned zero records in this scope.",
                ),
            ),
            GreenwaldCaseSourceFamily(
                source_family="ownership_search",
                status="not_collected",
                records_collected=None,
                warnings=("Ownership search was not collected.",),
            ),
        ),
        evidence=evidence,
        assumptions=(assumption,),
        artifacts=(reference,),
        validation_report=GreenwaldValidationReport(
            company="Example Co",
            criteria=(
                GreenwaldCriterionValidation(
                    criterion="earnings_power",
                    status="insufficient_evidence",
                    readiness_status="incomplete",
                    evidence_ids=("evidence:cash:2025",),
                    assumption_names=("normalized-maintenance-capex",),
                    unresolved_comparison_ids=("cash-period-change",),
                    quantitative_artifacts=("comparison:cash-period-change",),
                    external_research_required=True,
                    limitations=(
                        "Maintenance capex is not yet independently reviewed.",
                    ),
                ),
            ),
        ),
        unresolved_items=(
            GreenwaldCaseIssue(
                issue_id="ownership-history",
                status="unknown",
                description="Ownership history has not been collected.",
                source_family="ownership_search",
            ),
            GreenwaldCaseIssue(
                issue_id="cash-period-comparability",
                status="not_comparable",
                description="The cash observations cover different fiscal periods.",
                source_family="company_facts",
                evidence_ids=("evidence:cash:2025", "evidence:cash:2024"),
            ),
        ),
        market_observations=(
            GreenwaldCaseMarketObservation(
                price=Decimal("42.5000"),
                currency="USD",
                observed_at=datetime(2026, 1, 6, 15, 30, tzinfo=timezone.utc),
                source=SourceRef(
                    kind="manual",
                    uri="research://market-price/example",
                ),
                source_sha256="c" * 64,
                price_basis="raw_close",
                provider_close=Decimal("42.5000"),
                adjusted_close=Decimal("41.7500"),
                provider_symbol="TEST",
                exchange="NMS",
                exchange_timezone="America/New_York",
                dividends=Decimal("0.50"),
                stock_splits="2.0",
                retrieved_at=datetime(2026, 1, 6, 16, 0, tzinfo=timezone.utc),
            ),
        ),
        warnings=("SEC collection retained a warning.",),
    )
    return GreenwaldCaseBundleArchive(
        case_sha256=case.content_sha256,
        case=case,
        artifacts=(artifact,),
    )


class GreenwaldCaseReportTests(unittest.TestCase):
    def test_report_is_deterministic(self):
        archive = _archive()
        self.assertEqual(
            render_greenwald_case_report(archive),
            render_greenwald_case_report(archive),
        )

    def test_report_preserves_unknown_and_zero_as_distinct_states(self):
        report = render_greenwald_case_report(_archive())

        self.assertIn("| company_facts | collected | 0 |", report)
        self.assertIn("| ownership_search | not_collected | unknown |", report)
        self.assertIn("Ownership history has not been collected.", report)

    def test_report_links_artifact_values_to_evidence_and_assumptions(self):
        report = render_greenwald_case_report(_archive())

        self.assertIn("normalized-maintenance-capex", report)
        self.assertIn("evidence:cash:2025", report)
        self.assertIn("evidence:cash:2024", report)
        self.assertIn("1.2300", report)
        self.assertIn("comparison:cash-period-change", report)
        self.assertIn("cash-period-comparability", report)

    def test_report_keeps_not_comparable_and_validation_states_explicit(self):
        report = render_greenwald_case_report(_archive())

        self.assertIn("not_comparable", report)
        self.assertIn("insufficient_evidence", report)
        self.assertIn("incomplete", report)
        self.assertIn(
            "Maintenance capex is not yet independently reviewed.", report
        )

    def test_report_includes_source_and_market_provenance(self):
        report = render_greenwald_case_report(_archive())

        self.assertIn("research://market-price/example", report)
        self.assertIn("raw_close", report)
        self.assertIn("Provider close", report)
        self.assertIn("Adjusted close", report)
        self.assertIn("42.5000", report)
        self.assertIn("41.7500", report)
        self.assertIn("TEST", report)
        self.assertIn("NMS", report)
        self.assertIn("America/New_York", report)
        self.assertIn("0.50", report)
        self.assertIn("2.0", report)
        self.assertIn("2026-01-06T16:00:00+00:00", report)
        self.assertIn("c" * 64, report)
        self.assertIn(
            "Company facts returned zero records in this scope.", report
        )
        self.assertIn(
            "https://data.sec.gov/api/xbrl/companyfacts/CIK0000000123.json",
            report,
        )
        self.assertIn("d" * 64, report)
        self.assertIn("SEC collection retained a warning.", report)
        self.assertIn("Source snapshot SHA-256", report)
        self.assertIn("Source manifest SHA-256", report)

    def test_report_does_not_add_valuation_conclusions(self):
        report = render_greenwald_case_report(_archive())

        self.assertIn(
            "performs no calculations, issuer selection or accounting judgments",
            report,
        )
        self.assertNotIn("BUY", report)
        self.assertNotIn("SELL", report)


if __name__ == "__main__":
    unittest.main()
