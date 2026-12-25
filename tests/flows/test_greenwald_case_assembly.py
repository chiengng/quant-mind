"""Tests for the Greenwald case assembly and validator integration."""

import tempfile
import unittest
from datetime import date, datetime, timezone
from pathlib import Path
from types import SimpleNamespace

from quantmind.flows.greenwald_case_assembly import (
    assemble_greenwald_research_case,
)
from quantmind.flows.sec_greenwald_research import SecGreenwaldSourceScope
from quantmind.knowledge import GreenwaldCaseSourceFamily
from quantmind.knowledge.greenwald_case_bundle import (
    export_greenwald_case_bundle,
)
from scripts.render_greenwald_case_report import main as render_case_report
from quantmind.preprocess.sec_edgar import SecIssuer
from quantmind.preprocess.sec_greenwald_readiness import (
    SecGreenwaldReadinessReport,
)


def _bundle(*, issuer_name="Example Co", source_count=0):
    readiness = SecGreenwaldReadinessReport(
        issuer_cik="0000000123",
        issuer_name=issuer_name,
        criteria=(),
        coverage_snapshot_sha256="a" * 64,
        warnings=("Readiness coverage is incomplete.",),
    )
    scopes = (
        SecGreenwaldSourceScope(
            source_family="company_facts",
            forms=("10-K",),
            start_date=date(2025, 1, 1),
            end_date=date(2025, 12, 31),
            record_limit=10,
            records_collected=source_count,
            source_urls=(
                "https://data.sec.gov/api/xbrl/companyfacts/CIK0000000123.json",
            ),
            auto_discovered=False,
        ),
        SecGreenwaldSourceScope(
            source_family="ownership_search",
            forms=("SC 13D",),
            start_date=date(2025, 1, 1),
            end_date=date(2025, 12, 31),
            record_limit=5,
            records_collected=0,
            source_urls=(),
            auto_discovered=True,
        ),
    )
    return SimpleNamespace(
        issuer=SecIssuer(cik="0000000123", name="Example Co"),
        readiness=readiness,
        source_scopes=scopes,
        warnings=("SEC collection retained a source warning.",),
    )


def _assemble(bundle=None, **overrides):
    values = {
        "case_id": "example-co-fy2025",
        "created_at": datetime(2026, 1, 6, tzinfo=timezone.utc),
        "valuation_date": date(2026, 1, 6),
        "information_cutoff": date(2025, 12, 31),
        "reporting_period": "FY2025",
        "period_type": "fiscal_year",
        "currency": "USD",
        "monetary_unit": "USD millions",
        "share_unit": "million shares",
        "source_snapshot_sha256": "b" * 64,
        "source_manifest_sha256": "c" * 64,
        "source_family_states": (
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
                warnings=("Optional ownership search was not collected.",),
            ),
        ),
    }
    values.update(overrides)
    return assemble_greenwald_research_case(bundle or _bundle(), **values)


class GreenwaldCaseAssemblyTests(unittest.TestCase):
    def test_assembles_case_and_preserves_sec_source_scopes(self):
        case = _assemble()

        self.assertEqual(case.issuer_cik, "0000000123")
        self.assertEqual(case.issuer_name, "Example Co")
        self.assertEqual(case.schema_version, "1.1")
        self.assertEqual(case.validation_report.company, "Example Co")
        self.assertEqual(case.validation_report.criteria, ())
        self.assertEqual(
            case.warnings,
            (
                "SEC collection retained a source warning.",
                "Readiness coverage is incomplete.",
            ),
        )

        company_facts, ownership = case.source_families
        self.assertEqual(company_facts.status, "collected")
        self.assertEqual(company_facts.records_collected, 0)
        self.assertEqual(company_facts.forms, ("10-K",))
        self.assertEqual(company_facts.record_limit, 10)
        self.assertEqual(
            company_facts.source_urls,
            ("https://data.sec.gov/api/xbrl/companyfacts/CIK0000000123.json",),
        )
        self.assertFalse(company_facts.auto_discovered)

        self.assertEqual(ownership.status, "not_collected")
        self.assertIsNone(ownership.records_collected)
        self.assertTrue(ownership.auto_discovered)
        self.assertEqual(ownership.forms, ("SC 13D",))

    def test_does_not_infer_missing_source_family_statuses(self):
        with self.assertRaisesRegex(
            ValueError, "must cover exactly the SEC bundle source scopes"
        ):
            _assemble(source_family_states=())

    def test_rejects_collected_count_mismatch(self):
        states = (
            GreenwaldCaseSourceFamily(
                source_family="company_facts",
                status="collected",
                records_collected=1,
            ),
            GreenwaldCaseSourceFamily(
                source_family="ownership_search",
                status="not_collected",
                records_collected=None,
            ),
        )
        with self.assertRaisesRegex(
            ValueError, "does not match the SEC bundle scope"
        ):
            _assemble(source_family_states=states)

    def test_rejects_non_collected_state_when_scope_reports_records(self):
        bundle = _bundle(source_count=1)
        states = (
            GreenwaldCaseSourceFamily(
                source_family="company_facts",
                status="not_collected",
                records_collected=None,
            ),
            GreenwaldCaseSourceFamily(
                source_family="ownership_search",
                status="not_collected",
                records_collected=None,
            ),
        )
        with self.assertRaisesRegex(ValueError, "conflicts with records"):
            _assemble(bundle, source_family_states=states)

    def test_assembled_case_survives_bundle_export_and_report_cli(self):
        case = _assemble()

        with tempfile.TemporaryDirectory() as directory:
            archive_path = Path(directory) / "assembled-case.json"
            report_path = Path(directory) / "assembled-case.md"
            export_greenwald_case_bundle(case, archive_path)

            self.assertEqual(
                render_case_report(
                    [
                        "--input",
                        str(archive_path),
                        "--output",
                        str(report_path),
                        "--expected-case-sha256",
                        case.content_sha256,
                    ]
                ),
                0,
            )

            report = report_path.read_text(encoding="utf-8")
            self.assertIn("Example Co", report)
            self.assertIn("SEC collection retained a source warning.", report)
            self.assertIn(
                "| company_facts | collected | 0 |",
                report,
            )
            self.assertIn(
                "| ownership_search | not_collected | unknown |",
                report,
            )
            self.assertIn(
                "https://data.sec.gov/api/xbrl/companyfacts/"
                "CIK0000000123.json",
                report,
            )

    def test_rejects_readiness_for_a_different_issuer(self):
        with self.assertRaisesRegex(
            ValueError, "validation report company does not match case issuer"
        ):
            _assemble(bundle=_bundle(issuer_name="Different Co"))


if __name__ == "__main__":
    unittest.main()
