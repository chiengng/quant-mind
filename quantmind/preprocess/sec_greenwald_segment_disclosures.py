"""Conservative segment/business-mix evidence candidates from XBRL.

Dimension names are classified only through an exact, small US-GAAP axis
registry. This module does not infer reportable segments, aggregate facts, or
interpret business economics.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

from quantmind.preprocess.sec_dimensional_facts import (
    SecDimensionalFactInventory,
    SecDimensionalFactObservation,
)
from quantmind.preprocess.sec_dimensional_taxonomy import (
    SecDimensionalTaxonomyAssessment,
    SecDimensionalTaxonomyReview,
)
from quantmind.preprocess.sec_inline_xbrl import InlineXbrlUnit
from quantmind.preprocess.sec_taxonomy import TaxonomyData, TaxonomyLabel
from quantmind.preprocess.sec_xbrl_instance import XbrlInstanceUnit

SegmentMeasureClassification = Literal[
    "revenue",
    "operating_income",
    "assets",
    "depreciation_amortization",
    "capital_expenditures",
    "other_us_gaap_measure",
    "unclassified_measure",
]

SegmentAxisClassification = Literal[
    "business_segment",
    "product_or_service",
    "geography",
    "major_customer",
    "unclassified_dimension",
]


@dataclass(frozen=True, slots=True)
class SecGreenwaldSegmentDisclosureCandidate:
    """One fact/dimension observation offered for manual business-mix review."""

    observation_index: int
    observation: SecDimensionalFactObservation
    axis_classification: SegmentAxisClassification
    measure_classification: SegmentMeasureClassification
    axis: str
    axis_expanded: str | None
    member: str
    member_expanded: str | None
    dimension_kind: str
    dimension_location: str
    taxonomy_assessment: SecDimensionalTaxonomyAssessment
    unit_definition: InlineXbrlUnit | XbrlInstanceUnit | None
    axis_taxonomy_labels: tuple[TaxonomyLabel, ...]
    member_taxonomy_labels: tuple[TaxonomyLabel, ...]
    warnings: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class SecGreenwaldSegmentDisclosureReview:
    """Unaggregated dimensional candidates and their coverage diagnostics."""

    candidates: tuple[SecGreenwaldSegmentDisclosureCandidate, ...]
    observation_count: int
    dimension_count: int
    warnings: tuple[str, ...]


# Only exact standard axis local names under the US-GAAP namespace are
# classified. Issuer extension axes remain unclassified, even if their labels
# resemble segment terminology.
_US_GAAP_AXIS_CLASSIFICATIONS: dict[str, SegmentAxisClassification] = {
    "StatementBusinessSegmentsAxis": "business_segment",
    "BusinessSegmentsAxis": "business_segment",
    "OperatingSegmentsAxis": "business_segment",
    "ProductOrServiceAxis": "product_or_service",
    "GeographicalAreasAxis": "geography",
    "GeographicAreaAxis": "geography",
    "StatementGeographicalAxis": "geography",
    "EntityWideGeographicAreaAxis": "geography",
    "MajorCustomersAxis": "major_customer",
}


def _expanded_parts(value: str | None) -> tuple[str | None, str | None]:
    if not value:
        return None, None
    lexical = value.strip()
    if lexical.startswith("{") and "}" in lexical:
        namespace, local = lexical[1:].split("}", 1)
        return namespace, local
    if ":" in lexical:
        prefix, local = lexical.split(":", 1)
        return prefix, local
    return None, lexical


def _classify_axis(
    axis: str, expanded: str | None
) -> SegmentAxisClassification:
    namespace, local = _expanded_parts(expanded or axis)
    is_us_gaap = namespace == "us-gaap" or (
        namespace is not None and "fasb.org/us-gaap/" in namespace
    )
    if not is_us_gaap or local is None:
        return "unclassified_dimension"
    return _US_GAAP_AXIS_CLASSIFICATIONS.get(local, "unclassified_dimension")


# Exact US-GAAP concept names only. This classifies the reported measure,
# not its economic meaning or whether it is a reportable segment.
_US_GAAP_MEASURE_CLASSIFICATIONS: dict[str, SegmentMeasureClassification] = {
    "RevenueFromContractWithCustomerExcludingAssessedTax": "revenue",
    "SalesRevenueNet": "revenue",
    "Revenues": "revenue",
    "OperatingIncomeLoss": "operating_income",
    "Assets": "assets",
    "DepreciationDepletionAndAmortization": "depreciation_amortization",
    "PaymentsToAcquirePropertyPlantAndEquipment": "capital_expenditures",
}


def _classify_measure(concept: str) -> SegmentMeasureClassification:
    """Classify an exact standard US-GAAP concept; never infer extensions."""
    lexical = concept.strip()
    if lexical.startswith("{") and "}" in lexical:
        namespace, local = lexical[1:].split("}", 1)
        is_us_gaap = "fasb.org/us-gaap/" in namespace
    elif ":" in lexical:
        prefix, local = lexical.split(":", 1)
        is_us_gaap = prefix == "us-gaap"
    else:
        return "unclassified_measure"
    if not is_us_gaap:
        return "unclassified_measure"
    return _US_GAAP_MEASURE_CLASSIFICATIONS.get(local, "other_us_gaap_measure")


def assess_sec_greenwald_segment_disclosures(
    inventory: SecDimensionalFactInventory,
    taxonomy_review: SecDimensionalTaxonomyReview,
    *,
    units: tuple[InlineXbrlUnit | XbrlInstanceUnit, ...] = (),
    taxonomy_data: TaxonomyData | None = None,
) -> SecGreenwaldSegmentDisclosureReview:
    """Create review candidates from observed dimensional Inline or native XBRL facts.

    One candidate is emitted per observed fact/dimension pair. The original
    observation and complete taxonomy assessment remain attached. The unit
    reference is resolved only to its original source XBRL unit definition;
    no unit conversion, aggregation, annualization, or fact selection occurs.
    """
    unit_by_id = {unit.id: unit for unit in units}
    labels_by_qname: dict[str, list[TaxonomyLabel]] = {}
    if taxonomy_data is not None:
        for label in taxonomy_data.labels:
            if label.concept_qname:
                labels_by_qname.setdefault(label.concept_qname, []).append(
                    label
                )
    candidates: list[SecGreenwaldSegmentDisclosureCandidate] = []
    warnings = [*inventory.warnings, *taxonomy_review.warnings]
    assessed_pairs: set[tuple[int, str, str, str]] = set()

    for assessment in taxonomy_review.assessments:
        if assessment.observation_index >= len(inventory.observations):
            warnings.append(
                "A taxonomy assessment refers to an observation index outside "
                "the supplied dimensional inventory; it was not joined."
            )
            continue
        observation = inventory.observations[assessment.observation_index]
        dimension = assessment.dimension
        pair = (
            assessment.observation_index,
            dimension.axis,
            dimension.member,
            dimension.location,
        )
        assessed_pairs.add(pair)
        classification = _classify_axis(dimension.axis, dimension.axis_expanded)
        local_warnings = list(assessment.warnings)
        unit_definition = (
            unit_by_id.get(observation.unit_ref)
            if observation.unit_ref is not None
            else None
        )
        axis_tokens = {dimension.axis, dimension.axis_expanded}
        member_tokens = {dimension.member, dimension.member_expanded}
        axis_labels = tuple(
            label
            for token in axis_tokens
            if token is not None
            for label in labels_by_qname.get(token, ())
        )
        member_labels = tuple(
            label
            for token in member_tokens
            if token is not None
            for label in labels_by_qname.get(token, ())
        )
        if axis_labels or member_labels:
            local_warnings.append(
                "Accession-matched taxonomy labels are retained as descriptive "
                "discovery evidence only; they do not establish axis semantics, "
                "reportable-segment status, or member economic meaning."
            )
        if dimension.kind == "typed":
            local_warnings.append(
                "Typed dimension content is retained but not interpreted as a "
                "named segment member."
            )
        if classification == "unclassified_dimension":
            local_warnings.append(
                "Axis is not in the exact US-GAAP segment/business-mix registry; "
                "it remains an unclassified dimensional candidate."
            )
        if observation.is_nil:
            local_warnings.append(
                "The source fact is nil; no numeric value is available."
            )
        elif observation.value is None:
            local_warnings.append(
                "The source fact has no safely parsed Decimal value; raw value "
                "and Inline XBRL provenance remain in the observation."
            )
        if observation.unit_ref and unit_definition is None:
            local_warnings.append(
                "The XBRL unitRef could not be resolved in the supplied "
                "filing unit inventory."
            )
        if assessment.status not in {
            "explicit_member_found",
            "typed_axis_found",
        }:
            local_warnings.append(
                "Taxonomy membership is not fully validated; retain this row "
                "as a review lead rather than a confirmed segment member."
            )
        candidates.append(
            SecGreenwaldSegmentDisclosureCandidate(
                observation_index=assessment.observation_index,
                observation=observation,
                axis_classification=classification,
                measure_classification=_classify_measure(observation.concept),
                axis=dimension.axis,
                axis_expanded=dimension.axis_expanded,
                member=dimension.member,
                member_expanded=dimension.member_expanded,
                dimension_kind=dimension.kind,
                dimension_location=dimension.location,
                taxonomy_assessment=assessment,
                unit_definition=unit_definition,
                axis_taxonomy_labels=axis_labels,
                member_taxonomy_labels=member_labels,
                warnings=tuple(dict.fromkeys(local_warnings)),
            )
        )

    dimension_count = sum(
        len(observation.dimensions) for observation in inventory.observations
    )
    if not inventory.observations:
        warnings.append(
            "No dimensional XBRL observations were supplied. Segment "
            "disclosure coverage is unknown, not evidence that segment "
            "disclosures are absent."
        )
    if dimension_count and len(assessed_pairs) < dimension_count:
        warnings.append(
            f"{dimension_count - len(assessed_pairs)} dimensional observation(s) "
            "have no matching taxonomy assessment; their membership and "
            "classification remain unresolved."
        )
    if not candidates and inventory.observations:
        warnings.append(
            "No segment/business-mix candidates were produced from the supplied "
            "taxonomy assessments; check inventory-to-assessment coverage."
        )
    return SecGreenwaldSegmentDisclosureReview(
        candidates=tuple(candidates),
        observation_count=len(inventory.observations),
        dimension_count=dimension_count,
        warnings=tuple(dict.fromkeys(warnings)),
    )


__all__ = [
    "SecGreenwaldSegmentDisclosureCandidate",
    "SecGreenwaldSegmentDisclosureReview",
    "SegmentAxisClassification",
    "SegmentMeasureClassification",
    "assess_sec_greenwald_segment_disclosures",
]
