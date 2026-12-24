"""Tests for source-aware asset/claims table value candidates."""

from dataclasses import replace
from datetime import date
from decimal import Decimal

from quantmind.preprocess.sec_filing_narratives import SecFilingNarrativeSection
from quantmind.preprocess.sec_filing_tables import (
    SecFilingFootnoteEvidence,
    SecFilingTableCell,
    SecFilingTableEvidence,
    SecFilingTableIndex,
    SecFilingTableRow,
)
from quantmind.preprocess.sec_greenwald_asset_claim_table_values import (
    extract_sec_greenwald_asset_claim_table_values,
)
from quantmind.preprocess.sec_greenwald_asset_claim_tables import (
    discover_sec_greenwald_asset_claim_tables,
)


def make_table():
    source_record = SecFilingNarrativeSection(
        accession_number="0000001234-26-000001",
        issuer_cik="1234",
        issuer_name="Example Issuer",
        form="10-K",
        filing_date=date(2026, 2, 15),
        report_date=date(2025, 12, 31),
        primary_document="annual-report.htm",
        filename="annual-report.htm",
        is_primary=True,
        content_type="text/html",
        extraction_status="html_extracted",
        section_order=1,
        section_id="notes",
        heading="Notes",
        heading_kind="sec_item",
        heading_level=1,
        heading_path=("Notes",),
        line_start=8,
        line_end=40,
        text="",
        topics=(),
        matched_terms=(),
        source_url="https://sec.example/filing.htm",
        source_sha256="a" * 64,
        source_retrieved_at="2026-12-24T12:00:00+00:00",
    )
    header = SecFilingTableRow(
        0,
        (
            SecFilingTableCell(
                0, 0, "header", "Maturity bucket", None, 12, (), False
            ),
            SecFilingTableCell(0, 1, "header", "Amount", None, 12, (), False),
        ),
        True,
        12,
    )
    data = SecFilingTableRow(
        1,
        (
            SecFilingTableCell(
                1, 0, "data", "Less than one year", None, 13, (), False
            ),
            SecFilingTableCell(1, 1, "data", "123", None, 13, ("fn1",), False),
        ),
        False,
        13,
    )
    table = SecFilingTableEvidence(
        table_id="0000001234-26-000001:annual-report.htm:table-1",
        issuer_cik="1234",
        issuer_name="Example Issuer",
        accession_number="0000001234-26-000001",
        form="10-K",
        filing_date="2026-02-15",
        report_date="2025-12-31",
        filename="annual-report.htm",
        source_format="html",
        table_order=1,
        element_id="lease-table",
        source_line_start=10,
        source_line_end=30,
        section_id="notes",
        section_line_start=8,
        section_line_end=40,
        caption="Operating lease liabilities (USD millions FY 2025)",
        summary=None,
        rows=(header, data),
        truncated=False,
        source_url="https://sec.example/filing.htm",
        source_sha256="a" * 64,
        source_retrieved_at="2026-12-24T12:00:00+00:00",
        source_record=source_record,
    )
    return table


def test_asset_claim_value_candidate_preserves_raw_cell_and_context():
    table = make_table()
    index = SecFilingTableIndex("1234", "Example Issuer", (table,), (), ())
    discovered = discover_sec_greenwald_asset_claim_tables(index)
    review = extract_sec_greenwald_asset_claim_table_values(discovered)

    assert len(review.candidates) == 1
    candidate = review.candidates[0]
    assert candidate.table_candidate.table is table
    assert candidate.row_label == "Less than one year"
    assert candidate.raw_value == "123"
    assert candidate.parsed_value == Decimal("123")
    assert candidate.period_signals == ("FY 2025",)
    assert candidate.table_context == (
        "Operating lease liabilities (USD millions FY 2025)",
    )
    assert "USD" in candidate.unit_signals
    assert "millions" in candidate.unit_signals
    assert candidate.cell.references == ("fn1",)


def test_ambiguous_asset_claim_cell_is_retained_without_numeric_coercion():
    table = make_table()
    row = table.rows[1]
    cell = SecFilingTableCell(
        1, 1, "data", "123 estimate", None, 13, ("fn2",), False
    )
    altered = SecFilingTableRow(1, (row.cells[0], cell), False, 13)
    table = replace(table, rows=(table.rows[0], altered))
    review = extract_sec_greenwald_asset_claim_table_values(
        discover_sec_greenwald_asset_claim_tables(
            SecFilingTableIndex("1234", "Example Issuer", (table,), (), ())
        )
    )
    assert review.candidates[0].raw_value == "123 estimate"
    assert review.candidates[0].parsed_value is None
    assert review.candidates[0].cell.references == ("fn2",)
    assert review.candidates[0].unresolved_footnote_references == ("fn2",)
    assert any(
        "could not be resolved" in item
        for item in review.candidates[0].warnings
    )


def test_empty_asset_claim_table_review_is_unknown_not_zero():
    review = extract_sec_greenwald_asset_claim_table_values(
        discover_sec_greenwald_asset_claim_tables(
            SecFilingTableIndex("1234", "Example Issuer", (), (), ())
        )
    )
    assert review.candidates == ()
    assert any("unknown" in item for item in review.warnings)


def test_asset_claim_value_candidate_links_same_accession_footnote():
    table = make_table()
    footnote = SecFilingFootnoteEvidence(
        footnote_id="fn1",
        issuer_cik="1234",
        issuer_name="Example Issuer",
        accession_number=table.accession_number,
        form="10-K",
        filing_date="2026-02-15",
        report_date="2025-12-31",
        filename="annual-report.htm",
        source_format="html",
        text="Lease payments include variable amounts.",
        element_id="fn1",
        source_line_start=31,
        source_line_end=31,
        section_id="notes",
        section_line_start=8,
        section_line_end=40,
        source_url="https://sec.example/filing.htm",
        source_sha256="a" * 64,
        source_retrieved_at="2026-12-24T12:00:00+00:00",
        source_record=table.source_record,
    )
    unrelated = replace(
        footnote,
        footnote_id="fn1",
        accession_number="0000001234-25-000009",
        text="Unrelated prior filing footnote.",
    )
    discovered = discover_sec_greenwald_asset_claim_tables(
        SecFilingTableIndex(
            "1234", "Example Issuer", (table,), (footnote, unrelated), ()
        )
    )
    review = extract_sec_greenwald_asset_claim_table_values(discovered)

    assert review.candidates[0].cell.references == ("fn1",)
    assert review.candidates[0].referenced_footnotes == (footnote,)
    assert review.candidates[0].unresolved_footnote_references == ()
    assert review.candidates[0].referenced_footnotes[0].text == (
        "Lease payments include variable amounts."
    )
