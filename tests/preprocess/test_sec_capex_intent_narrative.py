"""Tests for narrative capex-intent discovery leads."""

from datetime import date

from quantmind.preprocess.sec_capex_intent_narrative import (
    index_sec_capex_intent_narrative_leads,
)
from quantmind.preprocess.sec_filing_narratives import SecFilingNarrativeSection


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
        line_end=100 + text.count("\\n"),
        text=text,
        topics=("operating_performance",),
        matched_terms=(),
        source_url="https://www.sec.gov/Archives/edgar/data/1/example.htm",
        source_sha256="a" * 64,
        source_retrieved_at="2025-02-16T00:00:00Z",
    )


def test_capex_intent_phrases_preserve_source_and_do_not_classify_spending():
    source = section(
        "We incurred maintenance capital expenditures of $12 million.\\n"
        "Growth capex supported a new production facility.\\n"
        "The company expects to expand capacity next year."
    )
    review = index_sec_capex_intent_narrative_leads((source,))

    assert review.section_count == 1
    assert len(review.leads) == 1
    lead = review.leads[0]
    assert lead.section is source
    assert lead.matched_terms == (
        "maintenance capital expenditures",
        "Growth capex",
    )
    assert "$12 million" in lead.excerpt
    assert lead.excerpt_line_start >= source.line_start
    assert "do not establish" in review.warnings[0]
    assert "not classify" not in lead.warning


def test_empty_capex_intent_coverage_is_unknown_not_zero():
    review = index_sec_capex_intent_narrative_leads(())
    assert review.leads == ()
    assert review.section_count == 0
    assert any("unknown" in warning for warning in review.warnings)
