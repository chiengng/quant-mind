"""End-to-end unified SEC evidence to Greenwald review tests."""

from dataclasses import replace
from decimal import Decimal
from types import SimpleNamespace

from quantmind.flows.greenwald_sec_evidence_review import (
    review_sec_unified_evidence_for_greenwald,
)
from quantmind.preprocess.sec_taxonomy import (
    TaxonomyConcept,
    TaxonomyData,
    TaxonomyLabel,
)
from quantmind.preprocess.sec_unified_financial_evidence import (
    SecFinancialEvidence,
    SecUnifiedFinancialEvidenceIndex,
)


def _evidence(evidence_id, source_kind, value):
    return SecFinancialEvidence(
        evidence_id=evidence_id,
        source_kind=source_kind,
        issuer_cik="0000000123",
        issuer_name="Example Corp",
        accession_number="0000000123-26-000001",
        form="10-K",
        filing_date="2026-02-15",
        report_date="2025-12-31",
        fiscal_year=2025,
        fiscal_period="FY",
        source_filename="filing.xml",
        taxonomy=None,
        concept="{http://fasb.org/us-gaap/2026}Revenues",
        concept_label="Revenue",
        raw_value=str(value),
        unit="USD",
        period_start="2025-01-01",
        period_end="2025-12-31",
        period_instant=None,
        context_ref="ctx",
        unit_ref="unit",
        decimals="0",
        precision=None,
        dimension_segments=None,
        dimensions=(),
        source=None,
        source_record=SimpleNamespace(decimal_value=Decimal(str(value))),
        context=object(),
        unit_definition=object(),
        period_forever=None,
        dimension_identity=(),
    )


def _taxonomy():
    return TaxonomyData(
        schema_urls=("https://example.test/us-gaap.xsd",),
        concepts=(
            TaxonomyConcept(
                name="Revenues",
                qname="{http://fasb.org/us-gaap/2026}Revenues",
                element_id=None,
                type_qname=None,
                substitution_group=None,
                period_type="duration",
                balance=None,
                abstract=False,
                nillable=True,
                source_url="https://example.test/us-gaap.xsd",
            ),
        ),
        relationships=(),
        labels=(),
        warnings=(),
    )


def test_review_pipeline_maps_adapts_and_compares_conflicting_sources():
    inline = _evidence("inline:1", "inline_xbrl", "100")
    native = _evidence("native:1", "native_xbrl", "95")
    index = SecUnifiedFinancialEvidenceIndex(
        issuer_cik="0000000123",
        issuer_name="Example Corp",
        evidence=(inline, native),
        warnings=(),
    )
    review = review_sec_unified_evidence_for_greenwald(
        index,
        taxonomies_by_accession={inline.accession_number: _taxonomy()},
    )
    assert [item.status for item in review.metric_review.candidates] == [
        "mapped",
        "mapped",
    ]
    assert len(review.observations) == 2
    assert len(review.comparisons) == 1
    assert review.comparisons[0].status == "conflict"
    assert review.comparisons[0].left_evidence_id == "inline:1"
    assert review.comparisons[0].right_evidence_id == "native:1"
    assert review.exclusions == ()


def test_review_pipeline_keeps_provisional_facts_out_of_comparisons():
    evidence = _evidence("inline:1", "inline_xbrl", "100")
    index = SecUnifiedFinancialEvidenceIndex(
        issuer_cik="0000000123",
        issuer_name="Example Corp",
        evidence=(evidence,),
        warnings=(),
    )
    review = review_sec_unified_evidence_for_greenwald(index)
    assert review.metric_review.candidates[0].status == "taxonomy_not_supplied"
    assert review.observations == ()
    assert review.comparisons == ()
    assert review.exclusions[0].evidence_id == "inline:1"


def test_review_pipeline_exposes_custom_taxonomy_label_leads_without_mapping():
    evidence = _evidence(
        "inline:custom",
        "inline_xbrl",
        "100",
    )
    evidence = replace(
        evidence,
        concept="{https://issuer.example/taxonomy}AdjustedRevenue",
    )
    taxonomy = TaxonomyData(
        schema_urls=("https://example.test/issuer.xsd",),
        concepts=(
            TaxonomyConcept(
                name="AdjustedRevenue",
                qname="{https://issuer.example/taxonomy}AdjustedRevenue",
                element_id=None,
                type_qname=None,
                substitution_group=None,
                period_type="duration",
                balance=None,
                abstract=False,
                nillable=True,
                source_url="https://example.test/issuer.xsd",
            ),
        ),
        relationships=(),
        labels=(
            TaxonomyLabel(
                concept_qname="{https://issuer.example/taxonomy}AdjustedRevenue",
                concept_href=None,
                role=None,
                language="en",
                text="Total revenue",
                source_url="https://example.test/issuer-labels.xml",
            ),
        ),
        warnings=(),
    )
    index = SecUnifiedFinancialEvidenceIndex(
        issuer_cik="0000000123",
        issuer_name="Example Corp",
        evidence=(evidence,),
        warnings=(),
    )
    review = review_sec_unified_evidence_for_greenwald(
        index,
        taxonomies_by_accession={evidence.accession_number: taxonomy},
    )
    assert review.metric_review.candidates[0].status == "unmapped"
    assert review.metric_review.candidates[0].metric is None
    assert (
        review.metric_review.discovery_candidates[0].proposed_metric
        == "revenue"
    )
    assert review.observations == ()
    assert review.comparisons == ()
    assert review.exclusions[0].evidence_id == "inline:custom"


def test_review_pipeline_keeps_forever_context_out_of_duration_metric_comparisons():
    evidence = replace(
        _evidence("inline:forever", "inline_xbrl", "100"),
        period_start=None,
        period_end=None,
        period_forever=True,
    )
    index = SecUnifiedFinancialEvidenceIndex(
        issuer_cik="0000000123",
        issuer_name="Example Corp",
        evidence=(evidence,),
        warnings=(),
    )
    review = review_sec_unified_evidence_for_greenwald(
        index,
        taxonomies_by_accession={evidence.accession_number: _taxonomy()},
    )
    assert (
        review.metric_review.candidates[0].status == "period_type_unavailable"
    )
    assert review.observations == ()
    assert review.comparisons == ()
    assert review.exclusions[0].evidence_id == "inline:forever"


def test_empty_unified_index_reports_unknown_coverage_not_zero():
    index = SecUnifiedFinancialEvidenceIndex(
        issuer_cik="0000000123",
        issuer_name="Example Corp",
        evidence=(),
        warnings=(),
    )
    review = review_sec_unified_evidence_for_greenwald(index)
    assert review.metric_review.candidates == ()
    assert review.observations == ()
    assert review.comparisons == ()
    assert any("unknown, not zero" in warning for warning in review.warnings)
