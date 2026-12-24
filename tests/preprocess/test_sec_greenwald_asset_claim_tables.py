"""Tests for source-preserving Greenwald asset/claims table discovery."""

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
from quantmind.preprocess.sec_greenwald_asset_claim_tables import (
    discover_sec_greenwald_asset_claim_tables,
)


def make_table(caption, *, truncated=False):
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
        heading="Notes to Financial Statements",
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
    row = SecFilingTableRow(
        row_index=0,
        cells=(
            SecFilingTableCell(0, 0, "data", caption, None, 12, (), False),
            SecFilingTableCell(0, 1, "data", "2025", None, 12, (), False),
        ),
        is_header=False,
        source_line=12,
    )
    return SecFilingTableEvidence(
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
        element_id="asset-claim-table",
        source_line_start=10,
        source_line_end=30,
        section_id="notes",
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


def test_asset_and_claim_table_candidates_preserve_source_table():
    table = make_table("Operating lease liabilities and debt maturities")
    review = discover_sec_greenwald_asset_claim_tables(
        SecFilingTableIndex("1234", "Example Issuer", (table,), (), ())
    )

    candidate = review.candidates[0]
    assert candidate.table is table
    assert candidate.dimensions == ("lease_commitments", "debt_maturities")
    assert candidate.table.accession_number == "0000001234-26-000001"
    assert candidate.table.source_sha256 == "a" * 64
    assert any("review leads only" in item for item in candidate.warnings)


def test_one_table_can_surface_multiple_asset_claim_dimensions():
    table = make_table(
        "Goodwill impairment, deferred tax assets and valuation allowance"
    )
    review = discover_sec_greenwald_asset_claim_tables(
        SecFilingTableIndex("1234", "Example Issuer", (table,), (), ())
    )

    assert review.candidates[0].dimensions == (
        "goodwill_and_intangibles",
        "tax_assets_and_liabilities",
    )


def test_replacement_cost_table_is_discovered_without_valuing_the_asset():
    table = make_table("Current replacement cost of property and equipment")
    review = discover_sec_greenwald_asset_claim_tables(
        SecFilingTableIndex("1234", "Example Issuer", (table,), (), ())
    )

    candidate = review.candidates[0]
    assert candidate.table is table
    assert candidate.dimensions == ("asset_reproduction_cost",)
    assert any("review leads only" in item for item in candidate.warnings)


def test_truncated_asset_claim_table_is_flagged():
    table = make_table("Defined benefit pension obligations", truncated=True)
    review = discover_sec_greenwald_asset_claim_tables(
        SecFilingTableIndex("1234", "Example Issuer", (table,), (), ())
    )
    assert any("truncated" in item for item in review.candidates[0].warnings)


def test_no_matching_tables_is_unknown_not_evidence_of_absence():
    table = make_table("Consolidated statement of operations")
    review = discover_sec_greenwald_asset_claim_tables(
        SecFilingTableIndex("1234", "Example Issuer", (table,), (), ())
    )
    assert review.candidates == ()
    assert any("unknown" in item for item in review.warnings)


def test_empty_table_index_is_unknown_asset_claim_coverage():
    review = discover_sec_greenwald_asset_claim_tables(
        SecFilingTableIndex("1234", "Example Issuer", (), (), ())
    )
    assert review.candidates == ()
    assert any("unknown" in item for item in review.warnings)


def test_asset_claim_review_preserves_filing_footnotes():
    table = make_table("Operating lease liabilities")
    footnote = SecFilingFootnoteEvidence(
        footnote_id="fn1",
        issuer_cik="1234",
        issuer_name="Example Issuer",
        accession_number="0000001234-26-000001",
        form="10-K",
        filing_date="2026-02-15",
        report_date="2025-12-31",
        filename="annual-report.htm",
        source_format="html",
        text="Amounts include variable lease payments.",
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
    other_accession_footnote = replace(
        footnote,
        footnote_id="other-filing-fn",
        accession_number="0000001234-25-000009",
    )
    review = discover_sec_greenwald_asset_claim_tables(
        SecFilingTableIndex(
            "1234",
            "Example Issuer",
            (table,),
            (footnote, other_accession_footnote),
            (),
        )
    )

    assert review.footnotes == (footnote,)
    assert review.footnotes[0].accession_number == table.accession_number
