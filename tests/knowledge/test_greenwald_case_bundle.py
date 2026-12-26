"""Tests for portable Greenwald case bundle export and replay."""

import json
import tempfile
import unittest
from datetime import date, datetime, timezone
from decimal import Decimal
from pathlib import Path

from pydantic import ValidationError

from quantmind.knowledge import (
    GreenwaldCaseMarketObservation,
    GreenwaldEvidenceReference,
    SourceRef,
)
from quantmind.knowledge.greenwald_case_bundle import (
    GreenwaldCaseBundleArchive,
    GreenwaldCaseBundleArtifact,
    export_greenwald_case_bundle,
    load_greenwald_case_bundle,
    load_greenwald_case_bundle_archive,
)
from quantmind.knowledge.greenwald_evidence_comparison import (
    GreenwaldEvidenceComparison,
)
from quantmind.knowledge.greenwald_research_case import (
    GreenwaldCaseArtifactReference,
    GreenwaldCaseSourceFamily,
    GreenwaldResearchCase,
)


def _case(
    *,
    evidence: tuple[GreenwaldEvidenceReference, ...] = (),
    artifacts: tuple[GreenwaldCaseArtifactReference, ...] = (),
) -> GreenwaldResearchCase:
    return GreenwaldResearchCase(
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
                source_hashes=("c" * 64,),
                forms=("10-K",),
                start_date=date(2025, 1, 1),
                end_date=date(2025, 12, 31),
                record_limit=10,
                source_urls=("https://data.sec.gov/companyfacts.json",),
            ),
            GreenwaldCaseSourceFamily(
                source_family="ownership_search",
                status="not_collected",
                records_collected=None,
                warnings=("Optional source not collected.",),
            ),
        ),
        evidence=evidence,
        artifacts=artifacts,
        market_observations=(
            GreenwaldCaseMarketObservation(
                price=Decimal("12.3400"),
                currency="USD",
                observed_at=datetime(2026, 1, 6, 15, 30, tzinfo=timezone.utc),
                source=SourceRef(
                    kind="manual",
                    uri="research://market-observation/example",
                ),
                source_sha256="d" * 64,
            ),
        ),
    )


class GreenwaldCaseBundleTests(unittest.TestCase):
    def test_export_import_round_trip_preserves_exact_manifest(self):
        case = _case()
        with tempfile.TemporaryDirectory() as directory:
            destination = Path(directory) / "nested" / "case.json"
            archive = export_greenwald_case_bundle(case, destination)
            replayed = load_greenwald_case_bundle(
                destination,
                expected_case_sha256=case.content_sha256,
            )

        self.assertEqual(archive.case_sha256, case.content_sha256)
        self.assertEqual(replayed.canonical_json(), case.canonical_json())
        self.assertEqual(replayed.content_sha256, case.content_sha256)
        self.assertEqual(replayed.information_cutoff, date(2025, 12, 31))
        self.assertEqual(
            replayed.market_observations[0].price,
            Decimal("12.3400"),
        )
        self.assertEqual(replayed.source_families[0].records_collected, 0)
        self.assertEqual(replayed.source_families[1].records_collected, None)
        self.assertEqual(
            replayed.source_families[1].status,
            "not_collected",
        )

    def test_archive_rejects_tampered_case_content(self):
        case = _case()
        payload = json.loads(
            GreenwaldCaseBundleArchive(
                case_sha256=case.content_sha256,
                case=case,
            ).canonical_json()
        )
        payload["case"]["issuer_name"] = "Different issuer"
        with self.assertRaisesRegex(
            ValidationError, "case_sha256 does not match canonical case content"
        ):
            GreenwaldCaseBundleArchive.model_validate(payload)

    def test_import_rejects_unsupported_archive_version(self):
        case = _case()
        payload = json.loads(
            GreenwaldCaseBundleArchive(
                case_sha256=case.content_sha256,
                case=case,
            ).canonical_json()
        )
        payload["bundle_format_version"] = "2.0"
        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory) / "case.json"
            source.write_text(json.dumps(payload), encoding="utf-8")
            with self.assertRaises(ValidationError):
                load_greenwald_case_bundle(source)

    def test_import_rejects_noncanonical_json(self):
        case = _case()
        archive = GreenwaldCaseBundleArchive(
            case_sha256=case.content_sha256,
            case=case,
        )
        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory) / "case.json"
            source.write_text(
                json.dumps(json.loads(archive.canonical_json()), indent=2),
                encoding="utf-8",
            )
            with self.assertRaisesRegex(ValueError, "not in canonical form"):
                load_greenwald_case_bundle(source)

    def test_typed_artifact_payload_round_trips_with_manifest_reference(self):
        evidence = (
            GreenwaldEvidenceReference(
                evidence_id="sec:cash:2025",
                relationship="supports",
                interpretation="As-filed cash observation.",
            ),
            GreenwaldEvidenceReference(
                evidence_id="sec:cash:2024",
                relationship="context",
                interpretation="Prior-period cash observation.",
            ),
        )
        comparison = GreenwaldEvidenceComparison(
            comparison_id="cash-period-change",
            metric_name="Cash and equivalents",
            unit="USD millions",
            left_evidence_id="sec:cash:2025",
            right_evidence_id="sec:cash:2024",
            status="period_change",
            value_delta=Decimal("1.2300"),
            percentage_change=Decimal("0.0450"),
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
        case = _case(evidence=evidence, artifacts=(reference,))
        archive = GreenwaldCaseBundleArchive(
            case_sha256=case.content_sha256,
            case=case,
            artifacts=(artifact,),
        )

        with tempfile.TemporaryDirectory() as directory:
            destination = Path(directory) / "case.json"
            export_greenwald_case_bundle(
                case, destination, artifacts=(artifact,)
            )
            replayed = load_greenwald_case_bundle_archive(destination)

        payload = replayed.artifacts[0].model_payload()
        self.assertIsInstance(payload, GreenwaldEvidenceComparison)
        self.assertEqual(payload.value_delta, Decimal("1.2300"))
        self.assertEqual(payload.percentage_change, Decimal("0.0450"))
        self.assertEqual(replayed.case.content_sha256, case.content_sha256)
        self.assertEqual(replayed.artifacts, archive.artifacts)

    def test_typed_manifest_reference_requires_matching_payload(self):
        artifact = GreenwaldCaseBundleArtifact.from_model(
            artifact_type="evidence_comparison",
            artifact_id="comparison:cash",
            payload=GreenwaldEvidenceComparison(
                comparison_id="cash",
                metric_name="Cash",
                unit="USD millions",
                left_evidence_id="evidence:left",
                right_evidence_id="evidence:right",
                status="consistent",
                explanation="The same-period observations agree.",
            ),
        )
        evidence = (
            GreenwaldEvidenceReference(
                evidence_id="evidence:left",
                relationship="supports",
                interpretation="First filed observation.",
            ),
            GreenwaldEvidenceReference(
                evidence_id="evidence:right",
                relationship="supports",
                interpretation="Second filed observation.",
            ),
        )
        reference = GreenwaldCaseArtifactReference(
            artifact_type="evidence_comparison",
            artifact_id=artifact.artifact_id,
            content_sha256=artifact.content_sha256,
            issuer_cik="0000000123",
            information_cutoff=date(2025, 12, 31),
            reporting_period="FY2025",
            unit="USD millions",
        )
        case = _case(evidence=evidence, artifacts=(reference,))
        with self.assertRaisesRegex(
            ValidationError, "must cover exactly the typed manifest references"
        ):
            GreenwaldCaseBundleArchive(
                case_sha256=case.content_sha256,
                case=case,
            )

    def test_typed_artifact_unit_must_match_manifest_reference(self):
        evidence = (
            GreenwaldEvidenceReference(
                evidence_id="evidence:left",
                relationship="supports",
                interpretation="First filed observation.",
            ),
            GreenwaldEvidenceReference(
                evidence_id="evidence:right",
                relationship="supports",
                interpretation="Second filed observation.",
            ),
        )
        comparison = GreenwaldEvidenceComparison(
            comparison_id="cash",
            metric_name="Cash",
            unit="USD millions",
            left_evidence_id="evidence:left",
            right_evidence_id="evidence:right",
            status="consistent",
            explanation="The same-period observations agree.",
        )
        artifact = GreenwaldCaseBundleArtifact.from_model(
            artifact_type="evidence_comparison",
            artifact_id="comparison:cash",
            payload=comparison,
        )
        reference = GreenwaldCaseArtifactReference(
            artifact_type="evidence_comparison",
            artifact_id=artifact.artifact_id,
            content_sha256=artifact.content_sha256,
            issuer_cik="0000000123",
            information_cutoff=date(2025, 12, 31),
            reporting_period="FY2025",
            unit="shares",
        )
        case = _case(evidence=evidence, artifacts=(reference,))
        with self.assertRaisesRegex(
            ValidationError, "bundle artifact unit does not match"
        ):
            GreenwaldCaseBundleArchive(
                case_sha256=case.content_sha256,
                case=case,
                artifacts=(artifact,),
            )

    def test_typed_artifact_hash_must_match_manifest_reference(self):
        evidence = (
            GreenwaldEvidenceReference(
                evidence_id="evidence:left",
                relationship="supports",
                interpretation="First filed observation.",
            ),
            GreenwaldEvidenceReference(
                evidence_id="evidence:right",
                relationship="supports",
                interpretation="Second filed observation.",
            ),
        )
        comparison = GreenwaldEvidenceComparison(
            comparison_id="cash",
            metric_name="Cash",
            unit="USD millions",
            left_evidence_id="evidence:left",
            right_evidence_id="evidence:right",
            status="consistent",
            explanation="The same-period observations agree.",
        )
        artifact = GreenwaldCaseBundleArtifact.from_model(
            artifact_type="evidence_comparison",
            artifact_id="comparison:cash",
            payload=comparison,
        )
        reference = GreenwaldCaseArtifactReference(
            artifact_type="evidence_comparison",
            artifact_id=artifact.artifact_id,
            content_sha256="e" * 64,
            issuer_cik="0000000123",
            information_cutoff=date(2025, 12, 31),
            reporting_period="FY2025",
            unit="USD millions",
        )
        case = _case(evidence=evidence, artifacts=(reference,))
        with self.assertRaisesRegex(
            ValidationError, "bundle artifact hash does not match"
        ):
            GreenwaldCaseBundleArchive(
                case_sha256=case.content_sha256,
                case=case,
                artifacts=(artifact,),
            )

    def test_typed_artifact_evidence_must_exist_in_manifest(self):
        evidence = (
            GreenwaldEvidenceReference(
                evidence_id="evidence:left",
                relationship="supports",
                interpretation="First filed observation.",
            ),
        )
        comparison = GreenwaldEvidenceComparison(
            comparison_id="cash",
            metric_name="Cash",
            unit="USD millions",
            left_evidence_id="evidence:left",
            right_evidence_id="evidence:right",
            status="consistent",
            explanation="The same-period observations agree.",
        )
        artifact = GreenwaldCaseBundleArtifact.from_model(
            artifact_type="evidence_comparison",
            artifact_id="comparison:cash",
            payload=comparison,
        )
        reference = GreenwaldCaseArtifactReference(
            artifact_type="evidence_comparison",
            artifact_id=artifact.artifact_id,
            content_sha256=artifact.content_sha256,
            issuer_cik="0000000123",
            information_cutoff=date(2025, 12, 31),
            reporting_period="FY2025",
            unit="USD millions",
        )
        case = _case(evidence=evidence, artifacts=(reference,))
        with self.assertRaisesRegex(
            ValidationError, "references evidence absent from case"
        ):
            GreenwaldCaseBundleArchive(
                case_sha256=case.content_sha256,
                case=case,
                artifacts=(artifact,),
            )

    def test_typed_artifact_reference_currency_must_match_case(self):
        evidence = (
            GreenwaldEvidenceReference(
                evidence_id="evidence:left",
                relationship="supports",
                interpretation="First filed observation.",
            ),
            GreenwaldEvidenceReference(
                evidence_id="evidence:right",
                relationship="supports",
                interpretation="Second filed observation.",
            ),
        )
        comparison = GreenwaldEvidenceComparison(
            comparison_id="cash",
            metric_name="Cash",
            unit="USD millions",
            left_evidence_id="evidence:left",
            right_evidence_id="evidence:right",
            status="consistent",
            explanation="The same-period observations agree.",
        )
        artifact = GreenwaldCaseBundleArtifact.from_model(
            artifact_type="evidence_comparison",
            artifact_id="comparison:cash",
            payload=comparison,
        )
        reference = GreenwaldCaseArtifactReference(
            artifact_type="evidence_comparison",
            artifact_id=artifact.artifact_id,
            content_sha256=artifact.content_sha256,
            issuer_cik="0000000123",
            information_cutoff=date(2025, 12, 31),
            reporting_period="FY2025",
            currency="EUR",
            unit="USD millions",
        )
        case = _case(evidence=evidence, artifacts=(reference,))
        with self.assertRaisesRegex(
            ValidationError, "bundle artifact currency does not match case"
        ):
            GreenwaldCaseBundleArchive(
                case_sha256=case.content_sha256,
                case=case,
                artifacts=(artifact,),
            )

    def test_artifact_type_requires_matching_domain_model(self):
        comparison = GreenwaldEvidenceComparison(
            comparison_id="cash",
            metric_name="Cash",
            unit="USD millions",
            left_evidence_id="evidence:left",
            right_evidence_id="evidence:right",
            status="consistent",
            explanation="The same-period observations agree.",
        )
        with self.assertRaisesRegex(
            TypeError, "must be GreenwaldAssetValueBridge"
        ):
            GreenwaldCaseBundleArtifact.from_model(
                artifact_type="asset_value",
                artifact_id="asset:cash",
                payload=comparison,
            )

    def test_v1_archive_without_typed_payloads_remains_readable(self):
        case = _case()
        archive = GreenwaldCaseBundleArchive(
            bundle_format_version="1.0",
            case_sha256=case.content_sha256,
            case=case,
        )
        self.assertNotIn("artifacts", json.loads(archive.canonical_json()))
        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory) / "legacy-case.json"
            source.write_text(archive.canonical_json(), encoding="utf-8")
            replayed = load_greenwald_case_bundle_archive(source)
        self.assertEqual(replayed.bundle_format_version, "1.0")
        self.assertEqual(replayed.case.content_sha256, case.content_sha256)

    def test_legacy_market_observation_archive_keeps_its_original_hash(self):
        case = _case()
        legacy_observation = GreenwaldCaseMarketObservation(
            price=Decimal("10.00"),
            currency="USD",
            observed_at=datetime(2026, 1, 6, 16, tzinfo=timezone.utc),
            source=SourceRef(
                kind="manual",
                uri="research://legacy-market-price/example",
            ),
            source_sha256="c" * 64,
        )
        case = case.model_copy(
            update={"market_observations": (legacy_observation,)}
        )
        archive = GreenwaldCaseBundleArchive(
            bundle_format_version="1.0",
            case_sha256=case.content_sha256,
            case=case,
        )
        payload = json.loads(archive.canonical_json())
        observation_payload = payload["case"]["market_observations"][0]
        for field_name in (
            "price_basis",
            "provider_close",
            "adjusted_close",
            "provider_symbol",
            "exchange",
            "exchange_timezone",
            "dividends",
            "stock_splits",
            "retrieved_at",
        ):
            self.assertNotIn(field_name, observation_payload)

        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory) / "legacy-market-case.json"
            source.write_text(archive.canonical_json(), encoding="utf-8")
            replayed = load_greenwald_case_bundle_archive(source)

        self.assertEqual(replayed.case_sha256, archive.case_sha256)
        replayed_observation = replayed.case.market_observations[0]
        self.assertEqual(replayed_observation.price_basis, "raw_close")
        self.assertIsNone(replayed_observation.provider_close)
        self.assertIsNone(replayed_observation.adjusted_close)

    def test_import_rejects_caller_expected_hash_mismatch(self):
        case = _case()
        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory) / "case.json"
            export_greenwald_case_bundle(case, source)
            with self.assertRaisesRegex(ValueError, "expected SHA-256"):
                load_greenwald_case_bundle(
                    source, expected_case_sha256="0" * 64
                )


if __name__ == "__main__":
    unittest.main()
