"""End-to-end test for the portable Greenwald bundle-to-report CLI."""

import tempfile
import unittest
from datetime import date, datetime, timezone
from pathlib import Path

from quantmind.knowledge.greenwald_case_bundle import (
    export_greenwald_case_bundle,
)
from quantmind.knowledge.greenwald_research_case import (
    GreenwaldCaseSourceFamily,
    GreenwaldResearchCase,
)
from scripts.render_greenwald_case_report import main


def _case() -> GreenwaldResearchCase:
    """Build a synthetic, explicitly unpopulated case for serialization tests."""
    return GreenwaldResearchCase(
        case_id="synthetic-empty-case",
        created_at=datetime(2026, 12, 25, tzinfo=timezone.utc),
        issuer_cik="0000000123",
        issuer_name="Synthetic Example Co",
        information_cutoff=date(2026, 12, 24),
        valuation_date=date(2026, 12, 25),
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
                status="not_collected",
                records_collected=None,
                warnings=("Synthetic test: no source records supplied.",),
            ),
        ),
    )


class GreenwaldCaseReportEndToEndTests(unittest.TestCase):
    def test_exported_bundle_renders_through_cli_without_losing_unknowns(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            archive_path = root / "case.json"
            report_path = root / "case.md"
            case = _case()
            export_greenwald_case_bundle(case, archive_path)

            self.assertEqual(
                main(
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
            self.assertIn("Synthetic Example Co", report)
            self.assertIn("not_collected", report)
            self.assertIn("| company_facts | not_collected | unknown |", report)
            self.assertIn("No evidence references supplied.", report)
            self.assertIn("No analyst assumptions supplied.", report)
            self.assertIn("No validation report supplied.", report)


if __name__ == "__main__":
    unittest.main()
