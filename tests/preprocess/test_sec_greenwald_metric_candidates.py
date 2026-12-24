"""Tests for exact, taxonomy-aware Greenwald metric candidates."""

from dataclasses import replace
from datetime import date
from decimal import Decimal
from types import SimpleNamespace

import pytest

from quantmind.preprocess.sec_edgar import SecFact, SecSource
from quantmind.preprocess.sec_greenwald_metric_candidates import (
    DEFAULT_METRIC_DEFINITIONS,
    SecGreenwaldMetricDefinition,
    map_sec_greenwald_metric_candidates,
)


def fact(
    *,
    taxonomy: str = "us-gaap",
    tag: str = "Revenues",
    accession: str | None = "0001",
    start: date | None = date(2024, 1, 1),
) -> SecFact:
    return SecFact(
        cik="0000000001",
        taxonomy=taxonomy,
        tag=tag,
        label=tag,
        value=Decimal("100"),
        unit="USD",
        start=start,
        end=date(2024, 12, 31),
        accession_number=accession,
        form="10-K",
        filed=date(2025, 2, 15),
        fiscal_year=2024,
        fiscal_period="FY",
        frame=None,
    )


def taxonomy(
    *,
    tag: str = "Revenues",
    period_type: str | None = "duration",
    namespace: str = "us-gaap",
):
    return SimpleNamespace(
        concepts=(
            SimpleNamespace(
                name=tag,
                qname=(
                    f"{{http://fasb.org/us-gaap/2025}}{tag}"
                    if namespace == "us-gaap"
                    else f"{{https://example.com/{namespace}}}{tag}"
                ),
                source_url="https://sec.example/taxonomy.xsd",
                period_type=period_type,
            ),
        )
    )


def test_exact_standard_mapping_validates_accession_taxonomy():
    source = fact()
    review = map_sec_greenwald_metric_candidates(
        (source,), taxonomies_by_accession={"0001": taxonomy()}
    )
    candidate = review.candidates[0]
    assert candidate.fact is source
    assert candidate.metric == "revenue"
    assert candidate.status == "mapped"
    assert candidate.taxonomy_concept_qnames == (
        "{http://fasb.org/us-gaap/2025}Revenues",
    )
    assert candidate.taxonomy_source_urls == (
        "https://sec.example/taxonomy.xsd",
    )


def test_company_facts_response_provenance_is_retained():
    source = fact()
    response_source = SecSource(
        url="https://data.sec.gov/api/xbrl/companyfacts/CIK0000000001.json",
        sha256="a" * 64,
        retrieved_at="2026-12-24T12:00:00+00:00",
    )
    review = map_sec_greenwald_metric_candidates(
        (source,),
        taxonomies_by_accession={"0001": taxonomy()},
        company_facts_source=response_source,
    )
    assert review.candidates[0].company_facts_source is response_source


def test_asset_and_owner_earnings_metrics_keep_instant_and_duration_periods():
    asset = fact(tag="PropertyPlantAndEquipmentNet", start=None)
    depreciation = fact(
        tag="DepreciationDepletionAndAmortization",
        start=date(2024, 1, 1),
    )
    dts = SimpleNamespace(
        concepts=(
            SimpleNamespace(
                name="PropertyPlantAndEquipmentNet",
                qname="{http://fasb.org/us-gaap/2025}PropertyPlantAndEquipmentNet",
                source_url="https://sec.example/taxonomy.xsd",
                period_type="instant",
            ),
            SimpleNamespace(
                name="DepreciationDepletionAndAmortization",
                qname=(
                    "{http://fasb.org/us-gaap/2025}DepreciationDepletionAndAmortization"
                ),
                source_url="https://sec.example/taxonomy.xsd",
                period_type="duration",
            ),
        )
    )
    review = map_sec_greenwald_metric_candidates(
        (asset, depreciation),
        taxonomies_by_accession={"0001": dts},
    )
    assert [item.metric for item in review.candidates] == [
        "property_plant_equipment_net",
        "depreciation_amortization",
    ]
    assert [item.status for item in review.candidates] == ["mapped", "mapped"]
    assert review.candidates[0].fact.start is None
    assert review.candidates[1].fact.start == date(2024, 1, 1)


def test_multiple_standard_tags_for_one_metric_remain_separate_candidates():
    first = fact(tag="LongTermDebt")
    second = fact(tag="LongTermDebtNoncurrent")
    dts = SimpleNamespace(
        concepts=(
            SimpleNamespace(
                name="LongTermDebt",
                qname="{http://fasb.org/us-gaap/2025}LongTermDebt",
                source_url="https://sec.example/taxonomy.xsd",
                period_type="instant",
            ),
            SimpleNamespace(
                name="LongTermDebtNoncurrent",
                qname="{http://fasb.org/us-gaap/2025}LongTermDebtNoncurrent",
                source_url="https://sec.example/taxonomy.xsd",
                period_type="instant",
            ),
        )
    )
    review = map_sec_greenwald_metric_candidates(
        (first, second),
        taxonomies_by_accession={"0001": dts},
    )
    assert len(review.candidates) == 2
    assert [item.metric for item in review.candidates] == [
        "long_term_debt",
        "long_term_debt",
    ]
    assert review.candidates[0].fact is first
    assert review.candidates[1].fact is second
    assert len(review.groups) == 1
    assert review.groups[0].status == "multiple_tags"
    assert review.groups[0].candidate_indices == (0, 1)


def test_same_tag_same_accession_different_values_are_flagged_not_resolved():
    first = fact(tag="Revenues")
    second = replace(first, value=Decimal("125"))
    review = map_sec_greenwald_metric_candidates(
        (first, second),
        taxonomies_by_accession={"0001": taxonomy()},
    )
    assert len(review.groups) == 1
    group = review.groups[0]
    assert group.status == "repeated_same_tag_same_accession"
    assert group.distinct_values == ("100", "125")
    assert group.same_tag_accession_value_conflict is True
    assert group.candidate_indices == (0, 1)
    assert any(
        "same exact tag and accession" in warning for warning in review.warnings
    )


def test_different_units_remain_separate_and_are_not_converted():
    first = fact(tag="Revenues")
    second = replace(first, unit="EUR")
    review = map_sec_greenwald_metric_candidates(
        (first, second),
        taxonomies_by_accession={"0001": taxonomy()},
    )
    assert len(review.groups) == 2
    assert {group.unit for group in review.groups} == {"USD", "EUR"}
    assert any("multiple exact units" in item for item in review.warnings)


def test_different_periods_remain_separate_and_are_not_annualized():
    first = fact(tag="Revenues")
    second = replace(first, start=date(2024, 7, 1))
    review = map_sec_greenwald_metric_candidates(
        (first, second),
        taxonomies_by_accession={"0001": taxonomy()},
    )
    assert len(review.groups) == 2
    assert any("multiple reported periods" in item for item in review.warnings)


def test_metric_groups_are_isolated_by_issuer_cik():
    first = fact()
    second = replace(first, cik="0000000002", accession_number="0002")
    review = map_sec_greenwald_metric_candidates(
        (first, second),
        taxonomies_by_accession={
            "0001": taxonomy(),
            "0002": taxonomy(),
        },
    )
    assert len(review.groups) == 2
    assert {group.cik for group in review.groups} == {
        "0000000001",
        "0000000002",
    }
    assert all(
        group.candidate_indices in {(0,), (1,)} for group in review.groups
    )
    assert not any(
        "multiple accessions" in warning for warning in review.warnings
    )


def test_multiple_accessions_remain_separate_versions():
    first = fact(tag="Revenues")
    second = replace(first, accession_number="0002")
    review = map_sec_greenwald_metric_candidates(
        (first, second),
        taxonomies_by_accession={
            "0001": taxonomy(),
            "0002": taxonomy(),
        },
    )
    assert len(review.groups) == 1
    assert review.groups[0].status == "multiple_accessions"
    assert review.groups[0].accessions == ("0001", "0002")
    assert any("no authoritative version" in item for item in review.warnings)


def test_unmapped_custom_tag_is_preserved_without_label_inference():
    source = fact(taxonomy="example", tag="AdjustedSales")
    review = map_sec_greenwald_metric_candidates(
        (source,),
        taxonomies_by_accession={
            "0001": taxonomy(tag="AdjustedSales", namespace="example")
        },
    )
    assert review.unmapped_facts == (source,)
    assert review.candidates[0].status == "unmapped"
    assert review.candidates[0].metric is None
    assert review.candidates[0].taxonomy_concept_qnames == (
        "{https://example.com/example}AdjustedSales",
    )
    assert review.groups == ()


def test_custom_tag_requires_an_explicit_mapping():
    source = fact(taxonomy="example", tag="AdjustedSales")
    definition = SecGreenwaldMetricDefinition(
        metric="revenue",
        taxonomy="example",
        tag="AdjustedSales",
        period_type="duration",
        description="Issuer-defined adjusted sales measure.",
        mapping_source="Analyst-approved explicit mapping",
        namespace_uri="https://example.com/example",
    )
    review = map_sec_greenwald_metric_candidates(
        (source,),
        taxonomies_by_accession={
            "0001": taxonomy(tag="AdjustedSales", namespace="example")
        },
        definitions=(definition,),
    )
    assert review.candidates[0].status == "mapped"
    assert review.candidates[0].metric == "revenue"


def test_custom_mapping_without_namespace_uri_remains_unverified():
    source = fact(taxonomy="example", tag="AdjustedSales")
    definition = SecGreenwaldMetricDefinition(
        metric="revenue",
        taxonomy="example",
        tag="AdjustedSales",
        period_type="duration",
        description="Issuer-defined adjusted sales measure.",
        mapping_source="Analyst-approved explicit mapping",
    )
    review = map_sec_greenwald_metric_candidates(
        (source,),
        taxonomies_by_accession={
            "0001": taxonomy(tag="AdjustedSales", namespace="example")
        },
        definitions=(definition,),
    )
    assert review.candidates[0].status == "taxonomy_namespace_unverified"


def test_missing_accession_taxonomy_is_provisional_not_failed_or_selected():
    source = fact()
    review = map_sec_greenwald_metric_candidates((source,))
    assert review.candidates[0].status == "taxonomy_not_supplied"
    assert review.candidates[0].metric == "revenue"
    assert "provisional" in review.candidates[0].warnings[0]


def test_taxonomy_concept_missing_is_explicit():
    source = fact()
    review = map_sec_greenwald_metric_candidates(
        (source,), taxonomies_by_accession={"0001": taxonomy(tag="OtherTag")}
    )
    assert review.candidates[0].status == "taxonomy_concept_not_found"


def test_ambiguous_taxonomy_local_name_is_not_resolved_by_prefix_guessing():
    source = fact()
    dts = SimpleNamespace(
        concepts=(
            SimpleNamespace(
                name="Revenues",
                qname="{http://fasb.org/us-gaap/2025}Revenues",
                source_url="https://sec.example/a.xsd",
                period_type="duration",
            ),
            SimpleNamespace(
                name="Revenues",
                qname="{https://other.example/taxonomy}Revenues",
                source_url="https://sec.example/b.xsd",
                period_type="duration",
            ),
        )
    )
    review = map_sec_greenwald_metric_candidates(
        (source,), taxonomies_by_accession={"0001": dts}
    )
    assert review.candidates[0].status == "taxonomy_concept_ambiguous"
    assert len(review.candidates[0].taxonomy_concept_qnames) == 2


def test_fact_period_type_must_match_definition_and_taxonomy():
    source = fact(start=None)
    review = map_sec_greenwald_metric_candidates(
        (source,),
        taxonomies_by_accession={"0001": taxonomy(period_type="duration")},
    )
    assert review.candidates[0].status == "period_type_mismatch"


def test_missing_taxonomy_period_type_is_provisional():
    source = fact()
    review = map_sec_greenwald_metric_candidates(
        (source,),
        taxonomies_by_accession={"0001": taxonomy(period_type=None)},
    )
    assert review.candidates[0].status == "period_type_unavailable"
    assert "provisional" in review.candidates[0].warnings[0]


def test_duplicate_registry_pair_is_rejected():
    definition = SecGreenwaldMetricDefinition(
        metric="revenue",
        taxonomy="us-gaap",
        tag="Revenues",
        period_type="duration",
        description="Revenue.",
        mapping_source="explicit",
    )
    with pytest.raises(ValueError, match="must not repeat"):
        map_sec_greenwald_metric_candidates(
            (fact(),), definitions=(definition, definition)
        )


def test_empty_facts_are_unknown_coverage():
    review = map_sec_greenwald_metric_candidates(())
    assert review.candidates == ()
    assert any("unknown" in warning for warning in review.warnings)


def test_extended_asset_and_claim_tags_are_exactly_registered():
    definitions = {
        (item.taxonomy, item.tag): item for item in DEFAULT_METRIC_DEFINITIONS
    }
    expected = {
        ("us-gaap", "ShortTermInvestments"): "short_term_investments",
        ("us-gaap", "OtherCurrentAssets"): "other_current_assets",
        ("us-gaap", "DeferredIncomeTaxAssetsNet"): "deferred_tax_assets",
        (
            "us-gaap",
            "OperatingLeaseLiabilityCurrent",
        ): "operating_lease_liabilities_current",
        (
            "us-gaap",
            "OperatingLeaseLiabilityNoncurrent",
        ): "operating_lease_liabilities_noncurrent",
        (
            "us-gaap",
            "PensionAndOtherPostretirementDefinedBenefitPlansLiabilitiesNoncurrent",
        ): "pension_obligations",
        ("us-gaap", "MinorityInterest"): "noncontrolling_interests",
        (
            "us-gaap",
            "PreferredStocksIncludingAdditionalPaidInCapital",
        ): "preferred_stock_claims",
    }
    for key, metric in expected.items():
        assert definitions[key].metric == metric


def test_current_accrued_liabilities_has_exact_instant_mapping():
    definitions = {
        (item.taxonomy, item.tag): item for item in DEFAULT_METRIC_DEFINITIONS
    }
    definition = definitions[("us-gaap", "AccruedLiabilitiesCurrent")]
    assert definition.metric == "accrued_liabilities_current"
    assert definition.period_type == "instant"


def test_custom_taxonomy_label_creates_discovery_only_metric_lead():
    source = fact(taxonomy="issuer", tag="NetSalesFromBeverages")
    qname = "{https://example.com/issuer}NetSalesFromBeverages"
    dts = SimpleNamespace(
        concepts=(
            SimpleNamespace(
                name="NetSalesFromBeverages",
                qname=qname,
                source_url="https://sec.example/issuer.xsd",
                period_type="duration",
            ),
        ),
        labels=(
            SimpleNamespace(
                concept_qname=qname,
                language="en",
                text="Net sales revenue from beverages",
                source_url="https://sec.example/issuer-labels.xml",
            ),
        ),
    )
    review = map_sec_greenwald_metric_candidates(
        (source,), taxonomies_by_accession={"0001": dts}
    )
    assert review.candidates[0].status == "unmapped"
    assert review.candidates[0].metric is None
    assert review.unmapped_facts == (source,)
    assert len(review.discovery_candidates) == 1
    lead = review.discovery_candidates[0]
    assert lead.fact is source
    assert lead.proposed_metric == "revenue"
    assert lead.taxonomy_concept_qname == qname
    assert lead.taxonomy_label == "Net sales revenue from beverages"
    assert lead.period_type == "duration"
    assert "not an explicit mapping" in lead.warning


def test_custom_taxonomy_metric_discovery_rejects_ambiguous_concepts_and_labels():
    source = fact(taxonomy="issuer", tag="AmbiguousSales")
    dts = SimpleNamespace(
        concepts=(
            SimpleNamespace(
                name="AmbiguousSales", qname="{urn:a}AmbiguousSales"
            ),
            SimpleNamespace(
                name="AmbiguousSales", qname="{urn:b}AmbiguousSales"
            ),
        ),
        labels=(
            SimpleNamespace(
                concept_qname="{urn:a}AmbiguousSales",
                language="en",
                text="Net sales revenue",
                source_url="https://sec.example/labels.xml",
            ),
        ),
    )
    review = map_sec_greenwald_metric_candidates(
        (source,), taxonomies_by_accession={"0001": dts}
    )
    assert review.discovery_candidates == ()
