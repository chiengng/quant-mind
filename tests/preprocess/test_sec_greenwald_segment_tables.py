"""Tests for source-preserving segment/business-mix table discovery."""

from dataclasses import replace
from datetime import date

from quantmind.preprocess.sec_filing_narratives import SecFilingNarrativeSection
from quantmind.preprocess.sec_filing_tables import (
    SecFilingFootnoteEvidence,
    SecFilingTableCell,
    SecFilingTableEvidence,
    SecFilingTableIndex,
    SecFilingTableRow,
)
from quantmind.preprocess.sec_greenwald_segment_tables import (
    discover_sec_greenwald_segment_tables,
)


def table(*, caption=None, cells=(), truncated=False):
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
    row = SecFilingTableRow(
        row_index=0,
        cells=tuple(
            SecFilingTableCell(
                row_index=0,
                cell_index=index,
                cell_type="data",
                text=value,
                element_id=None,
                source_line=12 + index,
                references=(),
            )
            for index, value in enumerate(cells)
        ),
        is_header=False,
        source_line=12,
    )
    return SecFilingTableEvidence(
        table_id="0001:10-k:table-1",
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
        caption=caption,
        summary=None,
        rows=(row,),
        truncated=truncated,
        source_url="https://sec.example/filing.htm",
        source_sha256="a" * 64,
        source_retrieved_at="2026-12-24T12:00:00+00:00",
        source_record=source_record,
    )


def test_segment_table_candidate_retains_original_table_and_provenance():
    source = table(
        caption="Revenue by operating segment and geography",
        cells=("North America", "Revenue", "Operating income"),
    )
    review = discover_sec_greenwald_segment_tables(
        SecFilingTableIndex(
            issuer_cik="1234",
            issuer_name="Example Issuer",
            tables=(source,),
            footnotes=(),
            warnings=(),
        )
    )

    candidate = review.candidates[0]
    assert candidate.table is source
    assert candidate.dimensions == ("business_segment", "geography")
    assert candidate.table.accession_number == "0000001234-26-000001"
    assert candidate.table.source_sha256 == "a" * 64
    assert candidate.table.rows[0].cells[1].text == "Revenue"


def test_product_service_and_customer_terms_are_review_signals_only():
    source = table(
        caption="Revenue by product line and major customers",
        cells=("Products", "Services"),
    )
    review = discover_sec_greenwald_segment_tables(
        SecFilingTableIndex("1234", "Example Issuer", (source,), (), ())
    )
    candidate = review.candidates[0]
    assert candidate.dimensions == ("product_or_service", "major_customer")
    assert any("do not establish" in item for item in candidate.warnings)


def test_truncated_table_is_explicitly_flagged():
    source = table(caption="Operating segments", truncated=True)
    review = discover_sec_greenwald_segment_tables(
        SecFilingTableIndex("1234", "Example Issuer", (source,), (), ())
    )
    assert any("truncated" in item for item in review.candidates[0].warnings)


def test_no_matching_tables_is_unknown_not_evidence_of_absence():
    source = table(
        caption="Consolidated balance sheet", cells=("Assets", "Cash")
    )
    review = discover_sec_greenwald_segment_tables(
        SecFilingTableIndex("1234", "Example Issuer", (source,), (), ())
    )
    assert review.candidates == ()
    assert any("unknown" in item for item in review.warnings)


def test_empty_table_index_is_unknown_segment_table_coverage():
    review = discover_sec_greenwald_segment_tables(
        SecFilingTableIndex("1234", "Example Issuer", (), (), ())
    )
    assert review.candidates == ()
    assert any("unknown" in item for item in review.warnings)


def test_segment_table_review_preserves_accession_scoped_footnotes():
    source = table(
        caption="Revenue by operating segment",
        cells=("North America", "Revenue"),
    )
    footnote = SecFilingFootnoteEvidence(
        footnote_id="segment-fn1",
        issuer_cik="1234",
        issuer_name="Example Issuer",
        accession_number=source.accession_number,
        form="10-K",
        filing_date="2026-02-15",
        report_date="2025-12-31",
        filename="annual-report.htm",
        source_format="html",
        text="Segment revenue includes intersegment eliminations.",
        element_id="segment-fn1",
        source_line_start=31,
        source_line_end=31,
        section_id="business",
        section_line_start=8,
        section_line_end=40,
        source_url="https://sec.example/filing.htm",
        source_sha256="a" * 64,
        source_retrieved_at="2026-12-24T12:00:00+00:00",
        source_record=source.source_record,
    )
    unrelated = replace(
        footnote,
        footnote_id="other-filing-fn1",
        accession_number="0000001234-25-000009",
    )
    review = discover_sec_greenwald_segment_tables(
        SecFilingTableIndex(
            "1234", "Example Issuer", (source,), (footnote, unrelated), ()
        )
    )

    assert review.footnotes == (footnote,)
