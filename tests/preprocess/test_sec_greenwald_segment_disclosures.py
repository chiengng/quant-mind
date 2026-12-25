"""Tests for source-preserving segment disclosure candidates."""

from quantmind.preprocess.sec_dimensional_facts import (
    SecDimensionalFactInventory,
    SecDimensionalFactObservation,
    SecDimensionalMember,
)
from quantmind.preprocess.sec_dimensional_taxonomy import (
    SecDimensionalTaxonomyAssessment,
    SecDimensionalTaxonomyReview,
)
from quantmind.preprocess.sec_greenwald_segment_disclosures import (
    assess_sec_greenwald_segment_disclosures,
)
from quantmind.preprocess.sec_inline_xbrl import InlineXbrlUnit
from quantmind.preprocess.sec_taxonomy import TaxonomyData, TaxonomyLabel
from quantmind.preprocess.sec_xbrl_instance import XbrlInstanceUnit


def observation(
    *,
    axis: str = "us-gaap:StatementBusinessSegmentsAxis",
    expanded: str | None = "us-gaap:StatementBusinessSegmentsAxis",
    member: str = "issuer:NorthAmericaMember",
    kind: str = "explicit",
    value=None,
    unit_ref: str | None = "USD",
):
    dimension = SecDimensionalMember(
        axis=axis,
        member=member,
        kind=kind,
        location="segment",
        axis_expanded=expanded,
        member_expanded=member,
    )
    fact = SecDimensionalFactObservation(
        concept="us-gaap:RevenueFromContractWithCustomerExcludingAssessedTax",
        context_ref="ctx1",
        unit_ref=unit_ref,
        raw_value="125",
        value=value,
        decimals="-3",
        precision=None,
        is_nil=False,
        hidden=False,
        period_start="2024-01-01",
        period_end="2024-12-31",
        period_instant=None,
        dimensions=(dimension,),
    )
    return fact, dimension


def review_for(fact, dimension, *, status="explicit_member_found"):
    assessment = SecDimensionalTaxonomyAssessment(
        observation_index=0,
        concept=fact.concept,
        context_ref=fact.context_ref,
        period_start=fact.period_start,
        period_end=fact.period_end,
        period_instant=fact.period_instant,
        dimension=dimension,
        status=status,
        matches=(),
        taxonomy_source_urls=("https://sec.example/taxonomy.xsd",),
        warnings=(),
    )
    return SecDimensionalTaxonomyReview((assessment,), ())


def test_standard_business_segment_axis_yields_original_candidate():
    fact, dimension = observation(value=125)
    inventory = SecDimensionalFactInventory((fact,), (dimension.axis,), ())
    unit = InlineXbrlUnit(
        id="USD",
        measures=("iso4217:USD",),
        numerator=(),
        denominator=(),
    )
    review = assess_sec_greenwald_segment_disclosures(
        inventory, review_for(fact, dimension), units=(unit,)
    )
    candidate = review.candidates[0]
    assert candidate.observation is fact
    assert candidate.axis_classification == "business_segment"
    assert candidate.measure_classification == "revenue"
    assert candidate.member == "issuer:NorthAmericaMember"
    assert candidate.unit_definition is unit
    assert candidate.taxonomy_assessment.taxonomy_source_urls == (
        "https://sec.example/taxonomy.xsd",
    )


def test_custom_extension_axis_is_not_inferred_from_its_name():
    fact, dimension = observation(
        axis="issuer:BusinessSegmentsAxis",
        expanded="issuer:BusinessSegmentsAxis",
        value=125,
    )
    inventory = SecDimensionalFactInventory((fact,), (dimension.axis,), ())
    review = assess_sec_greenwald_segment_disclosures(
        inventory, review_for(fact, dimension)
    )
    assert review.candidates[0].axis_classification == "unclassified_dimension"
    assert any(
        "exact US-GAAP" in item for item in review.candidates[0].warnings
    )


def test_typed_dimension_is_preserved_but_not_called_a_segment_member():
    fact, dimension = observation(
        axis="us-gaap:StatementBusinessSegmentsAxis",
        expanded="us-gaap:StatementBusinessSegmentsAxis",
        member="North America",
        kind="typed",
        value=125,
    )
    inventory = SecDimensionalFactInventory((fact,), (dimension.axis,), ())
    review = assess_sec_greenwald_segment_disclosures(
        inventory, review_for(fact, dimension, status="typed_axis_found")
    )
    candidate = review.candidates[0]
    assert candidate.dimension_kind == "typed"
    assert candidate.member == "North America"
    assert any("Typed dimension content" in item for item in candidate.warnings)


def test_unresolved_taxonomy_membership_remains_a_review_lead():
    fact, dimension = observation(value=None)
    inventory = SecDimensionalFactInventory((fact,), (dimension.axis,), ())
    review = assess_sec_greenwald_segment_disclosures(
        inventory,
        review_for(fact, dimension, status="member_not_found_unresolved"),
    )
    assert len(review.candidates) == 1
    assert any(
        "not fully validated" in item for item in review.candidates[0].warnings
    )
    assert any(
        "no safely parsed Decimal" in item
        for item in review.candidates[0].warnings
    )


def test_missing_assessment_is_unknown_coverage_not_absence():
    fact, dimension = observation(value=125)
    inventory = SecDimensionalFactInventory((fact,), (dimension.axis,), ())
    review = assess_sec_greenwald_segment_disclosures(
        inventory, SecDimensionalTaxonomyReview((), ())
    )
    assert review.candidates == ()
    assert review.dimension_count == 1
    assert any(
        "no matching taxonomy assessment" in item for item in review.warnings
    )


def test_empty_inventory_is_unknown_segment_coverage():
    review = assess_sec_greenwald_segment_disclosures(
        SecDimensionalFactInventory((), (), ()),
        SecDimensionalTaxonomyReview((), ()),
    )
    assert review.candidates == ()
    assert any("unknown" in item for item in review.warnings)


def test_extension_measure_is_not_classified_from_revenue_like_name():
    fact, dimension = observation(value=125)
    fact = SecDimensionalFactObservation(
        concept="issuer:RevenueLikeMeasure",
        context_ref=fact.context_ref,
        unit_ref=fact.unit_ref,
        raw_value=fact.raw_value,
        value=fact.value,
        decimals=fact.decimals,
        precision=fact.precision,
        is_nil=fact.is_nil,
        hidden=fact.hidden,
        period_start=fact.period_start,
        period_end=fact.period_end,
        period_instant=fact.period_instant,
        dimensions=fact.dimensions,
    )
    inventory = SecDimensionalFactInventory((fact,), (dimension.axis,), ())
    review = assess_sec_greenwald_segment_disclosures(
        inventory, review_for(fact, dimension)
    )
    assert review.candidates[0].measure_classification == "unclassified_measure"


def test_custom_axis_label_is_preserved_as_discovery_evidence_only():
    fact, dimension = observation(
        axis="issuer:OperatingSegmentsAxis",
        expanded="{https://example.com/issuer}OperatingSegmentsAxis",
        value=125,
    )
    inventory = SecDimensionalFactInventory((fact,), (dimension.axis,), ())
    label = TaxonomyLabel(
        concept_qname="{https://example.com/issuer}OperatingSegmentsAxis",
        concept_href=None,
        role="http://www.xbrl.org/2003/role/label",
        language="en",
        text="Operating segments",
        source_url="https://sec.example/issuer-labels.xml",
    )
    taxonomy = TaxonomyData(
        schema_urls=(),
        concepts=(),
        relationships=(),
        labels=(label,),
        warnings=(),
        dimensional_relationship_sets=(),
    )
    review = assess_sec_greenwald_segment_disclosures(
        inventory,
        review_for(fact, dimension),
        taxonomy_data=taxonomy,
    )
    candidate = review.candidates[0]
    assert candidate.axis_classification == "unclassified_dimension"
    assert candidate.axis_taxonomy_labels == (label,)
    assert candidate.axis_taxonomy_labels[0].source_url == (
        "https://sec.example/issuer-labels.xml"
    )
    assert any(
        "descriptive discovery evidence only" in warning
        for warning in candidate.warnings
    )


def test_native_xbrl_unit_definition_is_retained_without_conversion():
    fact, dimension = observation(value=125)
    inventory = SecDimensionalFactInventory((fact,), (dimension.axis,), ())
    unit = XbrlInstanceUnit(
        id="USD",
        measures=("iso4217:USD",),
        measures_expanded=("{http://www.xbrl.org/2003/iso4217}USD",),
        numerator=(),
        numerator_expanded=(),
        denominator=(),
        denominator_expanded=(),
        attributes=(),
        serialized_xml="<unit id='USD'/>",
    )
    review = assess_sec_greenwald_segment_disclosures(
        inventory, review_for(fact, dimension), units=(unit,)
    )
    candidate = review.candidates[0]
    assert candidate.unit_definition is unit
    assert candidate.observation is fact
    assert candidate.observation.value == 125
    assert candidate.warnings == ()
