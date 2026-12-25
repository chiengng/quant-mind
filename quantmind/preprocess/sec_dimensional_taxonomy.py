"""Compare filing dimensions with the filing's parsed taxonomy DTS.

This is a structural membership check only. It does not infer that a dimension
is a business segment, geography, product, or other accounting category.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

from quantmind.preprocess.sec_dimensional_facts import (
    SecDimensionalFactInventory,
    SecDimensionalMember,
)
from quantmind.preprocess.sec_taxonomy import (
    TaxonomyData,
    TaxonomyDimension,
    TaxonomyDimensionalRelationshipSet,
)

DimensionAssessmentStatus = Literal[
    "axis_not_found",
    "member_not_found",
    "member_not_found_unresolved",
    "member_found_unusable",
    "explicit_member_found",
    "typed_axis_found",
    "typed_axis_unresolved",
]


@dataclass(frozen=True, slots=True)
class SecDimensionalTaxonomyMatch:
    """One taxonomy relationship-set match for a filing dimension."""

    primary_item_qname: str
    hypercube_qname: str
    link_role: str | None
    arcrole: str | None
    context_element: str | None
    relationship_set_complete: bool
    dimension_complete: bool
    dimension_type: str
    domain_qname: str | None
    typed_domain_ref: str | None
    member_qname: str | None
    member_usable: bool | None
    warnings: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class SecDimensionalTaxonomyAssessment:
    """Structural taxonomy assessment retaining the original filing context."""

    observation_index: int
    concept: str
    context_ref: str
    period_start: str | None
    period_end: str | None
    period_instant: str | None
    period_forever: bool
    dimension: SecDimensionalMember
    status: DimensionAssessmentStatus
    matches: tuple[SecDimensionalTaxonomyMatch, ...]
    taxonomy_source_urls: tuple[str, ...]
    warnings: tuple[str, ...]
    period_forever: bool = False


@dataclass(frozen=True, slots=True)
class SecDimensionalTaxonomyReview:
    """All dimension-to-DTS comparisons for one filing inventory."""

    assessments: tuple[SecDimensionalTaxonomyAssessment, ...]
    warnings: tuple[str, ...]


def _tokens(dimension: SecDimensionalMember) -> set[str]:
    return {
        token
        for token in (
            dimension.axis,
            dimension.axis_expanded,
        )
        if token
    }


def _member_tokens(dimension: SecDimensionalMember) -> set[str]:
    return {
        token
        for token in (
            dimension.member,
            dimension.member_expanded,
        )
        if token
    }


def _taxonomy_sources(
    taxonomy: TaxonomyData,
    primary_item: str,
    hypercube: str,
    axis: str,
    member: str | None,
) -> tuple[str, ...]:
    names = {primary_item, hypercube, axis}
    if member:
        names.add(member)
    sources = {
        concept.source_url
        for concept in taxonomy.concepts
        if concept.qname in names and concept.source_url
    }
    sources.update(
        relationship.source_url
        for relationship in taxonomy.relationships
        if relationship.source_url
        and (relationship.from_qname in names or relationship.to_qname in names)
    )
    return tuple(sorted(sources))


def assess_dimensional_facts_against_taxonomy(
    inventory: SecDimensionalFactInventory,
    taxonomy: TaxonomyData,
) -> SecDimensionalTaxonomyReview:
    """Match observed filing axes/members against parsed DTS relationships.

    Only exact expanded-QName or lexical-QName matches are accepted. Prefix
    guessing, label matching, segment inference, aggregation, and accounting
    interpretation are intentionally excluded. An absent member is reported
    as not found only when the matching taxonomy dimension relationship is
    complete; otherwise the result remains unresolved.
    """
    assessments: list[SecDimensionalTaxonomyAssessment] = []
    review_warnings = list(inventory.warnings)
    review_warnings.extend(taxonomy.warnings)

    for observation_index, observation in enumerate(inventory.observations):
        for dimension in observation.dimensions:
            axis_tokens = _tokens(dimension)
            axis_matches: list[
                tuple[TaxonomyDimensionalRelationshipSet, TaxonomyDimension]
            ] = []
            for relationship_set in taxonomy.dimensional_relationship_sets:
                for taxonomy_dimension in relationship_set.dimensions:
                    if taxonomy_dimension.qname in axis_tokens:
                        axis_matches.append(
                            (relationship_set, taxonomy_dimension)
                        )

            matches: list[SecDimensionalTaxonomyMatch] = []
            member_tokens = _member_tokens(dimension)
            member_found = False
            member_unusable = False
            all_member_checks_complete = bool(axis_matches)
            sources: set[str] = set()
            local_warnings: list[str] = []

            for relationship_set, taxonomy_dimension in axis_matches:
                member_qname: str | None = None
                member_usable: bool | None = None
                if taxonomy_dimension.dimension_type == "explicit":
                    member_record = next(
                        (
                            candidate
                            for candidate in taxonomy_dimension.members
                            if candidate.qname in member_tokens
                        ),
                        None,
                    )
                    if member_record is not None:
                        member_found = True
                        member_qname = member_record.qname
                        member_usable = member_record.usable
                        if not member_record.usable:
                            member_unusable = True
                    elif taxonomy_dimension.complete:
                        pass
                    else:
                        all_member_checks_complete = False
                else:
                    member_found = True
                    member_qname = dimension.member_expanded or dimension.member
                    all_member_checks_complete = (
                        all_member_checks_complete
                        and taxonomy_dimension.complete
                    )

                relationship_warnings = [
                    *relationship_set.warnings,
                    *taxonomy_dimension.warnings,
                ]
                if (
                    dimension.location in {"segment", "scenario"}
                    and relationship_set.context_element
                    in {"segment", "scenario"}
                    and dimension.location != relationship_set.context_element
                ):
                    relationship_warnings.append(
                        "The context location of the observed dimension does "
                        "not match the taxonomy hypercube contextElement."
                    )
                match_warnings = tuple(dict.fromkeys(relationship_warnings))
                matches.append(
                    SecDimensionalTaxonomyMatch(
                        primary_item_qname=relationship_set.primary_item_qname,
                        hypercube_qname=relationship_set.hypercube_qname,
                        link_role=relationship_set.link_role,
                        arcrole=relationship_set.arcrole,
                        context_element=relationship_set.context_element,
                        relationship_set_complete=relationship_set.complete,
                        dimension_complete=taxonomy_dimension.complete,
                        dimension_type=taxonomy_dimension.dimension_type,
                        domain_qname=taxonomy_dimension.domain_qname,
                        typed_domain_ref=taxonomy_dimension.typed_domain_ref,
                        member_qname=member_qname,
                        member_usable=member_usable,
                        warnings=match_warnings,
                    )
                )
                sources.update(
                    _taxonomy_sources(
                        taxonomy,
                        relationship_set.primary_item_qname,
                        relationship_set.hypercube_qname,
                        taxonomy_dimension.qname,
                        member_qname,
                    )
                )
                local_warnings.extend(match_warnings)

            if not axis_matches:
                status: DimensionAssessmentStatus = "axis_not_found"
                local_warnings.append(
                    "No exact QName match for this filing axis was found in "
                    "the parsed dimensional relationship sets; prefix or "
                    "taxonomy resolution may be incomplete."
                )
            elif any(
                taxonomy_dimension.dimension_type == "typed"
                for _, taxonomy_dimension in axis_matches
            ):
                typed_dimensions = [
                    taxonomy_dimension
                    for _, taxonomy_dimension in axis_matches
                    if taxonomy_dimension.dimension_type == "typed"
                ]
                if all(item.typed_domain_ref for item in typed_dimensions):
                    status = "typed_axis_found"
                else:
                    status = "typed_axis_unresolved"
                    local_warnings.append(
                        "Typed dimension metadata is incomplete; the typed "
                        "member content is preserved but not interpreted."
                    )
            elif member_found and member_unusable:
                status = "member_found_unusable"
                local_warnings.append(
                    "The member exists in the taxonomy domain but is marked "
                    "unusable; it is not treated as a valid reportable member."
                )
            elif member_found:
                status = "explicit_member_found"
            elif all_member_checks_complete:
                status = "member_not_found"
                local_warnings.append(
                    "The member was not found in the complete matched "
                    "taxonomy domain tree; review QName resolution and filing "
                    "taxonomy completeness before treating this as an error."
                )
            else:
                status = "member_not_found_unresolved"
                local_warnings.append(
                    "The member was not found, but one or more matching "
                    "taxonomy domain trees are incomplete; membership is "
                    "unresolved rather than disproven."
                )

            assessments.append(
                SecDimensionalTaxonomyAssessment(
                    observation_index=observation_index,
                    concept=observation.concept,
                    context_ref=observation.context_ref,
                    period_start=observation.period_start,
                    period_end=observation.period_end,
                    period_instant=observation.period_instant,
                    period_forever=observation.period_forever,
                    dimension=dimension,
                    status=status,
                    matches=tuple(matches),
                    taxonomy_source_urls=tuple(sorted(sources)),
                    warnings=tuple(dict.fromkeys(local_warnings)),
                )
            )

    return SecDimensionalTaxonomyReview(
        assessments=tuple(assessments),
        warnings=tuple(dict.fromkeys(review_warnings)),
    )


__all__ = [
    "DimensionAssessmentStatus",
    "SecDimensionalTaxonomyMatch",
    "SecDimensionalTaxonomyAssessment",
    "SecDimensionalTaxonomyReview",
    "assess_dimensional_facts_against_taxonomy",
]
