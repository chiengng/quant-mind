"""Tests for source-aware, unaggregated segment table value candidates."""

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
from quantmind.preprocess.sec_greenwald_segment_table_values import (
    extract_sec_greenwald_segment_table_values,
)
from quantmind.preprocess.sec_greenwald_segment_tables import (
    discover_sec_greenwald_segment_tables,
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
        section_id="business",
        heading="Business",
        heading_kind="sec_item",
        heading_level=1,
        heading_path=("Business",),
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
        row_index=0,
        cells=(
            SecFilingTableCell(0, 0, "header", "Segment", None, 12, (), False),
            SecFilingTableCell(
                0,
                1,
                "header",
                "Revenue (USD millions) FY 2025",
                None,
                12,
                (),
                False,
            ),
        ),
        is_header=True,
        source_line=12,
    )
    data = SecFilingTableRow(
        row_index=1,
        cells=(
            SecFilingTableCell(
                1, 0, "header", "North America", None, 13, (), False
            ),
            SecFilingTableCell(1, 1, "data", "1,234", None, 13, (), False),
        ),
        is_header=True,
        source_line=13,
    )
    footnote_data = SecFilingTableRow(
        row_index=2,
        cells=(
            SecFilingTableCell(2, 0, "data", "Europe", None, 14, (), False),
            SecFilingTableCell(
                2, 1, "data", "(456)", None, 14, ("fn1",), False
            ),
        ),
        is_header=False,
        source_line=14,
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
        element_id="segment-table",
        source_line_start=10,
        source_line_end=30,
        section_id="business",
        section_line_start=8,
        section_line_end=40,
        caption="Revenue by operating segment",
        summary=None,
        rows=(header, data, footnote_data),
        truncated=False,
        source_url="https://sec.example/filing.htm",
        source_sha256="a" * 64,
        source_retrieved_at="2026-12-24T12:00:00+00:00",
        source_record=source_record,
    )
    return table


def test_value_candidates_keep_raw_cells_and_period_unit_context():
    table = make_table()
    table_index = SecFilingTableIndex(
        "1234", "Example Issuer", (table,), (), ()
    )
    discovered = discover_sec_greenwald_segment_tables(table_index)
    review = extract_sec_greenwald_segment_table_values(discovered)

    assert len(review.candidates) == 2
    first, second = review.candidates
    assert first.table_candidate.table is table
    assert first.row_label == "North America"
    assert first.raw_value == "1,234"
    assert first.parsed_value == Decimal("1234")
    assert first.measure_signals == ("revenue",)
    assert first.period_signals == ("FY 2025",)
    assert "USD" in first.unit_signals
    assert second.raw_value == "(456)"
    assert second.parsed_value == Decimal("-456")
    assert second.cell.references == ("fn1",)


def test_ambiguous_numeric_text_is_retained_without_decimal_value():
    table = make_table()
    row = table.rows[1]
    replacement = SecFilingTableCell(
        1, 1, "data", "1,23 note", None, 13, ("fn2",), False
    )
    altered = SecFilingTableRow(1, (row.cells[0], replacement), False, 13)
    table = replace(table, rows=(table.rows[0], altered, table.rows[2]))
    review = extract_sec_greenwald_segment_table_values(
        discover_sec_greenwald_segment_tables(
            SecFilingTableIndex("1234", "Example Issuer", (table,), (), ())
        )
    )
    assert review.candidates[0].raw_value == "1,23 note"
    assert review.candidates[0].parsed_value is None
    assert review.candidates[0].cell.references == ("fn2",)
    assert review.candidates[0].unresolved_footnote_references == ("fn2",)
    assert any(
        "could not be resolved" in item
        for item in review.candidates[0].warnings
    )
    assert any(
        "not a standalone" in item for item in review.candidates[0].warnings
    )


def test_missing_table_candidates_are_unknown_not_zero():
    review = extract_sec_greenwald_segment_table_values(
        discover_sec_greenwald_segment_tables(
            SecFilingTableIndex("1234", "Example Issuer", (), (), ())
        )
    )
    assert review.candidates == ()
    assert any("unknown" in item for item in review.warnings)


def test_segment_value_candidate_links_same_accession_footnote():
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
        text="Segment revenue includes intersegment eliminations.",
        element_id="fn1",
        source_line_start=31,
        source_line_end=31,
        section_id="business",
        section_line_start=8,
        section_line_end=40,
        source_url="https://sec.example/filing.htm",
        source_sha256="a" * 64,
        source_retrieved_at="2026-12-24T12:00:00+00:00",
        source_record=table.source_record,
    )
    unrelated = replace(
        footnote,
        accession_number="0000001234-25-000009",
        text="Unrelated prior filing footnote.",
    )
    review = extract_sec_greenwald_segment_table_values(
        discover_sec_greenwald_segment_tables(
            SecFilingTableIndex(
                "1234", "Example Issuer", (table,), (footnote, unrelated), ()
            )
        )
    )

    second = review.candidates[1]
    assert second.cell.references == ("fn1",)
    assert second.referenced_footnotes == (footnote,)
    assert second.unresolved_footnote_references == ()
    assert second.referenced_footnotes[0].text == (
        "Segment revenue includes intersegment eliminations."
    )
