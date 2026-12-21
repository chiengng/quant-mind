"""Offline tests for SEC evidence coverage and refresh diagnostics."""

import unittest
from datetime import date
from decimal import Decimal

from quantmind.preprocess.sec_edgar import (
    SecFact,
    SecFiling,
    SecFilingArchive,
    SecFilingArchiveArtifact,
    SecFilingArchiveCollection,
    SecFinancials,
    SecIssuer,
    SecSource,
)
from quantmind.preprocess.sec_evidence_coverage import (
    compare_sec_evidence_coverage,
    index_sec_evidence_coverage,
)
from quantmind.preprocess.sec_financial_statement_notes import (
    SecDatasetRow,
    SecFinancialStatementNotesCollection,
    SecFinancialStatementNotesDataset,
    SecFinancialStatementNotesTable,
)
from quantmind.preprocess.sec_unified_financial_evidence import (
    index_sec_financial_evidence,
)


def _filing(
    accession: str = "0000000123-24-000001",
    form: str = "10-K",
    filed: date = date(2024, 2, 15),
    report: date | None = date(2023, 12, 31),
) -> SecFiling:
    return SecFiling(
        cik="0000000123",
        accession_number=accession,
        form=form,
        filing_date=filed,
        report_date=report,
        primary_document="annual.htm",
    )


def _source(url: str, digest: str = "a" * 64) -> SecSource:
    return SecSource(
        url=url,
        sha256=digest,
        retrieved_at="2026-12-20T00:00:00+00:00",
    )


def _financials(
    *,
    filings: tuple[SecFiling, ...] | None = None,
    facts: tuple[SecFact, ...] | None = None,
    fact_digest: str = "a" * 64,
) -> SecFinancials:
    selected = filings or (
        _filing(),
        _filing(
            "0000000123-24-000002",
            "10-K/A",
            date(2024, 3, 1),
            date(2023, 12, 31),
        ),
        _filing(
            "0000000123-24-000003",
            "10-Q",
            date(2024, 5, 1),
            date(2024, 3, 31),
        ),
    )
    observations = facts
    if observations is None:
        observations = (
            SecFact(
                cik="0000000123",
                taxonomy="us-gaap",
                tag="Assets",
                label="Assets",
                value=Decimal("1000.00"),
                unit="USD",
                start=None,
                end=date(2023, 12, 31),
                accession_number=selected[0].accession_number,
                form=selected[0].form,
                filed=selected[0].filing_date,
                fiscal_year=2023,
                fiscal_period="FY",
                frame="CY2023",
            ),
        )
    return SecFinancials(
        issuer=SecIssuer("0000000123", "Example Corp"),
        filings=selected,
        facts=observations,
        normalized=(),
        sources=(
            _source("https://data.sec.gov/submissions/CIK0000000123.json"),
            _source(
                "https://data.sec.gov/api/xbrl/companyfacts/CIK0000000123.json",
                fact_digest,
            ),
        ),
        warnings=("financial collection warning",),
    )


def _notes() -> SecFinancialStatementNotesCollection:
    source = _source(
        "https://www.sec.gov/files/dera/2024q4_notes.zip", "b" * 64
    )
    sub = SecFinancialStatementNotesTable(
        "sub",
        (
            SecDatasetRow(
                (
                    ("adsh", "0000000123-24-000001"),
                    ("cik", "123"),
                    ("form", "10-K"),
                    ("filed", "20240215"),
                    ("period", "20231231"),
                )
            ),
            SecDatasetRow(
                (
                    ("adsh", "0000000123-24-000002"),
                    ("cik", "123"),
                    ("form", "10-K/A"),
                    ("filed", "20240301"),
                    ("period", "20231231"),
                )
            ),
        ),
    )
    num = SecFinancialStatementNotesTable(
        "num",
        (
            SecDatasetRow(
                (
                    ("adsh", "0000000123-24-000001"),
                    ("tag", "Assets"),
                    ("value", "1000.00"),
                )
            ),
        ),
        truncated=True,
    )
    dataset = SecFinancialStatementNotesDataset(
        source=source,
        accession_count=2,
        tables=(sub, num),
        warnings=("NUM table row limit reached.",),
    )
    return SecFinancialStatementNotesCollection(
        issuer=SecIssuer("0000000123", "Example Corp"),
        datasets=(dataset,),
        warnings=("notes collection warning",),
    )


def _archive() -> SecFilingArchiveCollection:
    filing = _filing()
    artifact = SecFilingArchiveArtifact(
        filing=filing,
        filename="annual.htm",
        declared_size=10,
        content_type="text/html",
        content="",
        extraction_status="skipped_per_file_limit",
        source=None,
        is_primary=True,
        error="Declared size exceeded configured limit.",
        raw_content=None,
    )
    document = SecFilingArchive(
        filing=filing,
        manifest_source=_source(
            "https://www.sec.gov/Archives/edgar/data/123/index.json",
            "c" * 64,
        ),
        listed_file_count=4,
        downloaded_bytes=0,
        artifacts=(artifact,),
        warnings=("archive artifact byte limit reached",),
    )
    return SecFilingArchiveCollection(
        issuer=SecIssuer("0000000123", "Example Corp"),
        documents=(document,),
        sources=(document.manifest_source,),
        warnings=("archive collection warning",),
    )


class SecEvidenceCoverageTests(unittest.TestCase):
    def test_multiple_additional_sources_receive_distinct_fingerprints(self):
        financials = _financials()
        extra_sources = (
            _source(
                "https://data.sec.gov/api/xbrl/inline-extra.json", "b" * 64
            ),
            _source(
                "https://data.sec.gov/api/xbrl/taxonomy-extra.json", "c" * 64
            ),
        )
        financials = SecFinancials(
            issuer=financials.issuer,
            filings=financials.filings,
            facts=financials.facts,
            normalized=financials.normalized,
            sources=(*financials.sources, *extra_sources),
            warnings=financials.warnings,
        )

        report = index_sec_evidence_coverage(financials=financials)
        additional = tuple(
            item
            for item in report.artifacts
            if item.source_kind == "sec_api_response"
        )

        self.assertEqual(len(additional), 2)
        self.assertEqual(len({item.source_key for item in additional}), 2)
        self.assertEqual(
            {item.url for item in additional},
            {source.url for source in extra_sources},
        )

    def test_reports_submission_companyfacts_notes_and_archive_coverage(self):
        financials = _financials()
        unified = index_sec_financial_evidence(company_facts=financials)
        report = index_sec_evidence_coverage(
            financials=financials,
            financial_statement_notes=_notes(),
            financial_evidence=unified,
            filing_archive=_archive(),
            requested_forms=("10-K", "10-K/A", "10-Q", "8-K"),
            start_date=date(2024, 1, 1),
            end_date=date(2024, 12, 31),
        )

        self.assertEqual(report.issuer_cik, "0000000123")
        self.assertEqual(report.requested_forms_not_observed, ("8-K",))
        self.assertEqual(report.observed_forms, ("10-K", "10-K/A", "10-Q"))
        self.assertEqual(len(report.amendment_accessions), 1)
        self.assertEqual(len(report.filing_accessions), 3)
        self.assertEqual(report.out_of_scope_accessions, ())
        self.assertEqual(len(report.snapshot_sha256), 64)

        submissions = report.by_source_kind("submissions")
        self.assertIsNotNone(submissions)
        self.assertEqual(submissions.record_count, 3)
        self.assertEqual(submissions.amendment_filing_count, 1)

        notes = report.by_source_kind("financial_statement_notes_archives")
        self.assertIsNotNone(notes)
        self.assertEqual(
            notes.metrics,
            (
                ("dataset_count", 1),
                ("dataset_accession_count_sum", 2),
                ("truncated_table_count", 1),
                ("missing_sub_table_count", 0),
            ),
        )

        archive = report.by_source_kind("filing_archive")
        self.assertIsNotNone(archive)
        self.assertEqual(dict(archive.metrics)["manifest_listed_file_count"], 4)
        self.assertEqual(dict(archive.metrics)["selected_artifact_count"], 1)
        self.assertEqual(
            dict(archive.metrics)["unselected_manifest_file_count"], 3
        )
        self.assertEqual(dict(archive.metrics)["artifact_error_count"], 1)
        self.assertIn("archive artifact byte limit reached", report.warnings)
        self.assertTrue(any("8-K" in warning for warning in report.warnings))

        # Unified Company Facts is not double-counted when its originating
        # SecFinancials collection was also supplied.
        company_facts = report.by_source_kind("company_facts")
        self.assertIsNotNone(company_facts)
        self.assertEqual(company_facts.record_count, 1)

    def test_reports_out_of_range_filings_without_reinterpreting_them(self):
        financials = _financials()
        report = index_sec_evidence_coverage(
            financials=financials,
            start_date=date(2024, 4, 1),
            end_date=date(2024, 6, 30),
        )
        self.assertEqual(
            report.out_of_scope_accessions,
            (
                "0000000123-24-000001",
                "0000000123-24-000002",
            ),
        )
        self.assertTrue(
            any("outside" in warning for warning in report.warnings)
        )

    def test_refresh_diff_finds_new_accessions_and_changed_source_hash(self):
        old = index_sec_evidence_coverage(financials=_financials())
        previous_filing_list = (
            _filing(),
            _filing(
                "0000000123-24-000004",
                "10-Q",
                date(2024, 8, 1),
                date(2024, 6, 30),
            ),
        )
        current_financials = _financials(
            filings=previous_filing_list,
            fact_digest="d" * 64,
        )
        current = index_sec_evidence_coverage(financials=current_financials)
        diff = compare_sec_evidence_coverage(old, current)

        self.assertEqual(
            diff.newly_observed_accessions,
            ("0000000123-24-000004",),
        )
        self.assertFalse(diff.no_longer_observed_accessions)
        self.assertTrue(
            any(
                item.source_key.startswith("company_facts:")
                and item.previous_sha256 == "a" * 64
                and item.current_sha256 == "d" * 64
                for item in diff.changed_artifacts
            )
        )

    def test_reports_source_scope_and_unobserved_forms_as_gaps(self):
        report = index_sec_evidence_coverage(
            financials=_financials(filings=(_filing(),)),
            requested_forms=("10-K", "8-K"),
        )
        self.assertEqual(report.requested_forms_not_observed, ("8-K",))
        self.assertTrue(
            any(
                "not proof that no SEC filings exist" in item
                for item in report.warnings
            )
        )

    def test_rejects_mixed_issuer_inputs_and_invalid_scope(self):
        financials = _financials()
        other = SecFinancialStatementNotesCollection(
            issuer=SecIssuer("0000000999", "Other Corp"),
            datasets=(),
            warnings=(),
        )
        with self.assertRaisesRegex(ValueError, "same issuer CIK"):
            index_sec_evidence_coverage(
                financials=financials,
                financial_statement_notes=other,
            )
        with self.assertRaisesRegex(ValueError, "on or before"):
            index_sec_evidence_coverage(
                financials=financials,
                start_date=date(2024, 2, 1),
                end_date=date(2024, 1, 1),
            )
        with self.assertRaisesRegex(ValueError, "at least one"):
            index_sec_evidence_coverage()

    def test_refresh_diff_rejects_different_issuers(self):
        first = index_sec_evidence_coverage(financials=_financials())
        second = index_sec_evidence_coverage(
            financials=SecFinancials(
                issuer=SecIssuer("0000000999", "Other Corp"),
                filings=(),
                facts=(),
                normalized=(),
                sources=(),
                warnings=(),
            )
        )
        with self.assertRaisesRegex(ValueError, "same issuer CIK"):
            compare_sec_evidence_coverage(first, second)


if __name__ == "__main__":
    unittest.main()
