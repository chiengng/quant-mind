"""Tests for portable Greenwald case bundle export and replay."""

import json
import tempfile
import unittest
from datetime import date, datetime, timezone
from decimal import Decimal
from pathlib import Path

from pydantic import ValidationError

from quantmind.knowledge import GreenwaldCaseMarketObservation, SourceRef
from quantmind.knowledge.greenwald_case_bundle import (
    GreenwaldCaseBundleArchive,
    export_greenwald_case_bundle,
    load_greenwald_case_bundle,
)
from quantmind.knowledge.greenwald_research_case import (
    GreenwaldCaseSourceFamily,
    GreenwaldResearchCase,
)


def _case() -> GreenwaldResearchCase:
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
                json.dumps(archive.model_dump(mode="json"), indent=2),
                encoding="utf-8",
            )
            with self.assertRaisesRegex(ValueError, "not in canonical form"):
                load_greenwald_case_bundle(source)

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
