"""Tests for versioned Greenwald research-case manifests."""

import unittest
from datetime import date, datetime, timezone
from decimal import Decimal

from pydantic import ValidationError

from quantmind.knowledge import (
    GreenwaldAnalystAssumption,
    GreenwaldCaseArtifactReference,
    GreenwaldCaseIssue,
    GreenwaldCaseMarketObservation,
    GreenwaldCaseSourceFamily,
    GreenwaldCriterionValidation,
    GreenwaldEvidenceReference,
    GreenwaldResearchCase,
    GreenwaldValidationReport,
    SourceRef,
)


def _case(**overrides):
    cutoff = date(2025, 12, 31)
    evidence = GreenwaldEvidenceReference(
        evidence_id="sec:companyfacts:cash",
        relationship="supports",
        interpretation="Filed cash and equivalents observation.",
    )
    assumption = GreenwaldAnalystAssumption(
        name="Replacement cost",
        value="Not supplied",
        unit="USD millions",
        rationale="Requires independent asset appraisal.",
        as_of=datetime(2026, 1, 5, tzinfo=timezone.utc),
        source=SourceRef(
            kind="manual", uri="research://assumptions/replacement-cost"
        ),
    )
    report = GreenwaldValidationReport(
        company="Example Co",
        criteria=(
            GreenwaldCriterionValidation(
                criterion="asset_value",
                status="insufficient_evidence",
                readiness_status="partial",
                evidence_ids=("sec:companyfacts:cash",),
                assumption_names=("Replacement cost",),
                unresolved_comparison_ids=("comparison:cash",),
                quantitative_artifacts=("asset_value",),
                external_research_required=True,
                limitations=("Replacement cost remains unknown.",),
            ),
        ),
    )
    artifact = GreenwaldCaseArtifactReference(
        artifact_type="asset_value",
        artifact_id="asset-bridge:1",
        content_sha256="c" * 64,
        issuer_cik="0000000123",
        information_cutoff=cutoff,
        reporting_period="FY2025",
        currency="USD",
        unit="USD millions",
        share_unit="million shares",
    )
    values = {
        "case_id": "example-co-fy2025",
        "created_at": datetime(2026, 1, 6, tzinfo=timezone.utc),
        "issuer_cik": "0000000123",
        "issuer_name": "Example Co",
        "information_cutoff": cutoff,
        "valuation_date": date(2026, 1, 6),
        "reporting_period": "FY2025",
        "period_type": "fiscal_year",
        "currency": "USD",
        "monetary_unit": "USD millions",
        "share_unit": "million shares",
        "source_snapshot_sha256": "a" * 64,
        "source_manifest_sha256": "b" * 64,
        "source_families": (
            GreenwaldCaseSourceFamily(
                source_family="company_facts",
                status="collected",
                records_collected=0,
                source_hashes=("d" * 64,),
            ),
            GreenwaldCaseSourceFamily(
                source_family="ownership_search",
                status="not_collected",
                records_collected=None,
                warnings=("Optional ownership search was not requested.",),
            ),
        ),
        "evidence": (evidence,),
        "assumptions": (assumption,),
        "artifacts": (artifact,),
        "validation_report": report,
        "unresolved_items": (
            GreenwaldCaseIssue(
                issue_id="replacement-cost",
                status="unknown",
                description="Replacement cost has not been supplied.",
                evidence_ids=("sec:companyfacts:cash",),
            ),
        ),
        "market_observations": (
            GreenwaldCaseMarketObservation(
                price=Decimal("101.2500"),
                currency="USD",
                observed_at=datetime(2026, 1, 7, 15, 30, tzinfo=timezone.utc),
                source=SourceRef(
                    kind="http",
                    uri="https://market.example.invalid/quote",
                    fetched_at=datetime(
                        2026, 1, 7, 15, 31, tzinfo=timezone.utc
                    ),
                    content_hash="e" * 64,
                ),
                source_sha256="e" * 64,
            ),
        ),
        "warnings": ("A replacement-cost appraisal remains outstanding.",),
    }
    values.update(overrides)
    return GreenwaldResearchCase(**values)


class GreenwaldResearchCaseTests(unittest.TestCase):
    def test_canonical_json_round_trips_and_hash_is_stable(self):
        case = _case()
        payload = case.canonical_json()
        restored = GreenwaldResearchCase.model_validate_json(payload)

        self.assertEqual(restored, case)
        self.assertEqual(restored.content_sha256, case.content_sha256)
        self.assertIn('"price":"101.2500"', payload)
        self.assertEqual(
            restored.market_observations[0].observed_at.date(),
            date(2026, 1, 7),
        )
        self.assertNotEqual(
            restored.market_observations[0].observed_at.date(),
            restored.information_cutoff,
        )

    def test_unknown_is_not_zero_and_uncollected_is_not_zero(self):
        case = _case()
        collected = next(
            item
            for item in case.source_families
            if item.source_family == "company_facts"
        )
        uncollected = next(
            item
            for item in case.source_families
            if item.source_family == "ownership_search"
        )
        unknown = case.unresolved_items[0]

        self.assertEqual(collected.records_collected, 0)
        self.assertIsNone(uncollected.records_collected)
        self.assertEqual(unknown.status, "unknown")

        with self.assertRaisesRegex(ValidationError, "must remain unknown"):
            GreenwaldCaseSourceFamily(
                source_family="ownership_search",
                status="not_collected",
                records_collected=0,
            )

    def test_source_family_scope_bounds_and_urls_are_validated(self):
        with self.assertRaisesRegex(
            ValidationError, "start_date must not follow end_date"
        ):
            GreenwaldCaseSourceFamily(
                source_family="filing_archive",
                status="collected",
                records_collected=0,
                start_date=date(2025, 12, 31),
                end_date=date(2025, 1, 1),
            )

        with self.assertRaisesRegex(ValidationError, "forms must be unique"):
            GreenwaldCaseSourceFamily(
                source_family="filing_archive",
                status="collected",
                records_collected=0,
                forms=("10-K", "10-K"),
            )

        with self.assertRaisesRegex(
            ValidationError, "source_urls must be unique"
        ):
            GreenwaldCaseSourceFamily(
                source_family="filing_archive",
                status="collected",
                records_collected=0,
                source_urls=(
                    "https://sec.example/filing",
                    "https://sec.example/filing",
                ),
            )

    def test_rejects_artifact_from_another_issuer_or_cutoff(self):
        wrong_issuer = GreenwaldCaseArtifactReference(
            artifact_type="asset_value",
            artifact_id="wrong-issuer",
            content_sha256="c" * 64,
            issuer_cik="0000000999",
            information_cutoff=date(2025, 12, 31),
        )
        with self.assertRaisesRegex(
            ValidationError, "does not match case issuer"
        ):
            _case(artifacts=(wrong_issuer,))

        with self.assertRaisesRegex(
            ValidationError, "does not match case cutoff"
        ):
            _case(
                artifacts=(
                    GreenwaldCaseArtifactReference(
                        artifact_type="asset_value",
                        artifact_id="wrong-cutoff",
                        content_sha256="c" * 64,
                        issuer_cik="0000000123",
                        information_cutoff=date(2025, 9, 30),
                    ),
                )
            )

    def test_rejects_duplicate_assumption_names(self):
        duplicate = GreenwaldAnalystAssumption(
            name="Replacement cost",
            value="Unknown",
            unit="USD millions",
            rationale="Second assumption with an ambiguous identifier.",
            as_of=datetime(2026, 1, 5, tzinfo=timezone.utc),
            source=SourceRef(
                kind="manual",
                uri="research://assumptions/replacement-cost-second",
            ),
        )
        with self.assertRaisesRegex(
            ValidationError, "assumption names must be unique"
        ):
            _case(assumptions=(_case().assumptions[0], duplicate))

    def test_validation_report_must_resolve_evidence_and_assumptions(self):
        with self.assertRaisesRegex(
            ValidationError, "evidence IDs must be present"
        ):
            _case(evidence=(), unresolved_items=())

        with self.assertRaisesRegex(
            ValidationError, "assumption names must be present"
        ):
            _case(assumptions=())

    def test_rejects_invalid_source_hash_and_naive_timestamp(self):
        with self.assertRaisesRegex(ValidationError, "source_snapshot_sha256"):
            _case(source_snapshot_sha256="not-a-hash")

        with self.assertRaisesRegex(ValidationError, "timezone-aware"):
            _case(created_at=datetime(2026, 1, 6))

    def test_market_observation_rejects_non_finite_price(self):
        with self.assertRaisesRegex(ValidationError, "finite number"):
            GreenwaldCaseMarketObservation(
                price=Decimal("NaN"),
                currency="USD",
                observed_at=datetime(2026, 1, 7, tzinfo=timezone.utc),
                source=SourceRef(kind="manual", uri="research://market-price"),
                source_sha256="e" * 64,
            )


if __name__ == "__main__":
    unittest.main()
