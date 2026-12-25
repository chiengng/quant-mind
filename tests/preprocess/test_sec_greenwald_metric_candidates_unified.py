"""Tests for unified SEC evidence metric discovery."""

from dataclasses import replace

from quantmind.preprocess.sec_greenwald_metric_candidates import (
    SecGreenwaldMetricDefinition,
)
from quantmind.preprocess.sec_greenwald_metric_candidates_unified import (
    map_sec_unified_greenwald_metric_candidates,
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


def _taxonomy(
    *,
    name="Revenues",
    qname="{http://fasb.org/us-gaap/2026}Revenues",
    period="duration",
):
    return TaxonomyData(
        schema_urls=("https://example.test/taxonomy.xsd",),
        concepts=(
            TaxonomyConcept(
                name=name,
                qname=qname,
                element_id=None,
                type_qname=None,
                substitution_group=None,
                period_type=period,
                balance=None,
                abstract=False,
                nillable=True,
                source_url="https://example.test/taxonomy.xsd",
            ),
        ),
        relationships=(),
        labels=(),
        warnings=(),
    )


def _evidence(
    source_kind="inline_xbrl",
    *,
    concept="{http://fasb.org/us-gaap/2026}Revenues",
    taxonomy=None,
    start="2025-01-01",
    end="2025-12-31",
):
    return SecFinancialEvidence(
        evidence_id=f"{source_kind}:accession:000001",
        source_kind=source_kind,
        issuer_cik="0000000123",
        issuer_name="Example Corp",
        accession_number="0000000123-26-000001",
        form="10-K",
        filing_date="2026-02-15",
        report_date="2025-12-31",
        fiscal_year=2025,
        fiscal_period="FY",
        source_filename="filing.htm",
        taxonomy=taxonomy,
        concept=concept,
        concept_label="Revenue",
        raw_value="100",
        unit="USD",
        period_start=start,
        period_end=end,
        period_instant=(
            end if start is None and source_kind == "company_facts" else None
        ),
        context_ref="ctx1",
        unit_ref="unit1",
        decimals="0",
        precision=None,
        dimension_segments=None,
        dimensions=(),
        source=None,
        source_record=object(),
    )


def _index(*items):
    return SecUnifiedFinancialEvidenceIndex(
        issuer_cik="0000000123",
        issuer_name="Example Corp",
        evidence=tuple(items),
        warnings=(),
    )


def test_inline_and_native_xbrl_use_expanded_concept_qname_and_keep_source():
    inline = _evidence("inline_xbrl")
    native = replace(_evidence("native_xbrl"), evidence_id="native:1")
    review = map_sec_unified_greenwald_metric_candidates(
        _index(inline, native),
        taxonomies_by_accession={inline.accession_number: _taxonomy()},
    )
    assert [item.status for item in review.candidates] == ["mapped", "mapped"]
    assert [item.metric for item in review.candidates] == ["revenue", "revenue"]
    assert review.candidates[0].evidence is inline
    assert review.candidates[1].evidence is native


def test_company_facts_exact_taxonomy_tag_maps_without_rewriting_source():
    evidence = _evidence(
        "company_facts",
        concept="Revenues",
        taxonomy="us-gaap",
        start="2025-01-01",
    )
    review = map_sec_unified_greenwald_metric_candidates(
        _index(evidence),
        taxonomies_by_accession={evidence.accession_number: _taxonomy()},
    )
    assert review.candidates[0].status == "mapped"
    assert review.candidates[0].evidence is evidence


def test_unknown_period_and_unmapped_custom_tag_are_not_inferred():
    forever = _evidence("native_xbrl", start=None, end=None)
    custom = replace(
        _evidence("inline_xbrl"),
        evidence_id="custom:1",
        concept="{https://issuer.example/taxonomy}AdjustedRevenue",
    )
    review = map_sec_unified_greenwald_metric_candidates(
        _index(forever, custom),
        taxonomies_by_accession={forever.accession_number: _taxonomy()},
    )
    assert review.candidates[0].status == "period_type_unavailable"
    assert review.candidates[0].metric == "revenue"
    assert review.candidates[1].status == "unmapped"
    assert review.candidates[1].metric is None


def test_accession_taxonomy_is_required_for_validation():
    evidence = _evidence()
    review = map_sec_unified_greenwald_metric_candidates(_index(evidence))
    assert review.candidates[0].status == "taxonomy_not_supplied"
    assert review.candidates[0].metric == "revenue"


def test_custom_mapping_requires_explicit_namespace_and_exact_concept():
    evidence = _evidence(
        concept="{https://issuer.example/taxonomy}AdjustedRevenue"
    )
    definition = SecGreenwaldMetricDefinition(
        metric="revenue",
        taxonomy="issuer",
        tag="AdjustedRevenue",
        period_type="duration",
        description="Issuer-defined revenue concept.",
        mapping_source="Approved explicit mapping",
        namespace_uri="https://issuer.example/taxonomy",
    )
    taxonomy = _taxonomy(
        name="AdjustedRevenue",
        qname="{https://issuer.example/taxonomy}AdjustedRevenue",
    )
    review = map_sec_unified_greenwald_metric_candidates(
        _index(evidence),
        taxonomies_by_accession={evidence.accession_number: taxonomy},
        definitions=(definition,),
    )
    assert review.candidates[0].status == "mapped"
    assert review.candidates[0].metric == "revenue"


def test_financial_statement_note_instant_uses_taxonomy_period_type():
    evidence = _evidence(
        "financial_statement_notes",
        concept="Assets",
        taxonomy="us-gaap/2025",
        start=None,
        end="2025-12-31",
    )
    taxonomy = _taxonomy(
        name="Assets",
        qname="{http://fasb.org/us-gaap/2025}Assets",
        period="instant",
    )
    review = map_sec_unified_greenwald_metric_candidates(
        _index(evidence),
        taxonomies_by_accession={evidence.accession_number: taxonomy},
    )
    assert review.candidates[0].status == "mapped"
    assert review.candidates[0].metric == "total_assets"


def test_end_only_observation_is_not_assumed_instant_for_duration_concept():
    evidence = _evidence(
        "financial_statement_notes",
        concept="Revenues",
        taxonomy="us-gaap/2025",
        start=None,
        end="2025-12-31",
    )
    review = map_sec_unified_greenwald_metric_candidates(
        _index(evidence),
        taxonomies_by_accession={evidence.accession_number: _taxonomy()},
    )
    assert review.candidates[0].status == "period_type_unavailable"


def test_custom_inline_concept_label_is_discovery_only_not_mapped():
    evidence = _evidence(
        "inline_xbrl",
        concept="{https://issuer.example/taxonomy}AdjustedRevenue",
    )
    taxonomy = _taxonomy(
        name="AdjustedRevenue",
        qname="{https://issuer.example/taxonomy}AdjustedRevenue",
    )
    taxonomy = TaxonomyData(
        schema_urls=taxonomy.schema_urls,
        concepts=taxonomy.concepts,
        relationships=taxonomy.relationships,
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
    review = map_sec_unified_greenwald_metric_candidates(
        _index(evidence),
        taxonomies_by_accession={evidence.accession_number: taxonomy},
    )
    assert review.candidates[0].status == "unmapped"
    assert review.candidates[0].metric is None
    assert len(review.discovery_candidates) == 1
    assert review.discovery_candidates[0].proposed_metric == "revenue"
    assert review.discovery_candidates[0].evidence is evidence
    assert "not an explicit mapping" in review.discovery_candidates[0].warning
