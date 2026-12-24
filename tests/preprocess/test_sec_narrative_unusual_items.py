"""Tests for narrative-only unusual-item discovery leads."""

from datetime import date

from quantmind.preprocess.sec_filing_narratives import SecFilingNarrativeSection
from quantmind.preprocess.sec_narrative_unusual_items import (
    index_sec_narrative_unusual_item_leads,
)


def section(text: str) -> SecFilingNarrativeSection:
    return SecFilingNarrativeSection(
        accession_number="0000000001-25-000001",
        issuer_cik="0000000001",
        issuer_name="Example Corp",
        form="10-K",
        filing_date=date(2025, 2, 15),
        report_date=date(2024, 12, 31),
        primary_document="example-20241231.htm",
        filename="example-20241231.htm",
        is_primary=True,
        content_type="text/html",
        extraction_status="html_extracted",
        section_order=4,
        section_id="item-7",
        heading="Management Discussion and Analysis",
        heading_kind="sec_item",
        heading_level=2,
        heading_path=("Part II", "Item 7"),
        line_start=100,
        line_end=100 + text.count("\n"),
        text=text,
        topics=("operating_performance", "legal_and_regulatory"),
        matched_terms=("restructuring", "settlement"),
        source_url="https://www.sec.gov/Archives/edgar/data/1/example.htm",
        source_sha256="a" * 64,
        source_retrieved_at="2025-02-16T00:00:00Z",
    )


def test_narrative_phrase_matches_preserve_source_and_are_not_adjudications():
    source = section(
        "We recorded restructuring charges during the year.\n"
        "The company also disclosed a litigation settlement expense.\n"
        "Restructuring activity may continue next year."
    )
    review = index_sec_narrative_unusual_item_leads((source,))

    assert review.section_count == 1
    assert {lead.category for lead in review.leads} == {
        "restructuring",
        "litigation_or_settlement",
    }
    restructuring = next(
        lead for lead in review.leads if lead.category == "restructuring"
    )
    assert restructuring.section is source
    assert restructuring.matched_terms == ("restructuring", "Restructuring")
    assert "restructuring charges" in restructuring.excerpt
    assert restructuring.excerpt_line_start >= source.line_start
    assert "does not prove" in review.warnings[0]
    assert "recurring operating costs" in restructuring.warning


def test_narrative_discovery_deduplicates_category_per_section():
    source = section(
        "Goodwill impairment was recorded. A further asset impairment charge "
        "was recognized in another business."
    )
    review = index_sec_narrative_unusual_item_leads((source,))
    impairment = tuple(
        lead for lead in review.leads if lead.category == "impairment"
    )
    assert len(impairment) == 1
    assert impairment[0].matched_terms == (
        "Goodwill impairment",
        "asset impairment",
    )


def test_empty_narrative_coverage_is_unknown_not_evidence_of_absence():
    review = index_sec_narrative_unusual_item_leads(())
    assert review.leads == ()
    assert review.section_count == 0
    assert any("unknown" in warning for warning in review.warnings)
