"""Greenwald metric candidates across the unified SEC evidence index."""

from __future__ import annotations

from dataclasses import dataclass

from quantmind.preprocess.sec_greenwald_metric_candidates import (
    _DISCOVERY_LABEL_PATTERNS,
    _mapping_namespace_status,
    DEFAULT_METRIC_DEFINITIONS,
    MetricMappingStatus,
    SecGreenwaldMetricDefinition,
)
from quantmind.preprocess.sec_taxonomy import TaxonomyData
from quantmind.preprocess.sec_unified_financial_evidence import (
    SecFinancialEvidence,
    SecUnifiedFinancialEvidenceIndex,
)


@dataclass(frozen=True, slots=True)
class SecUnifiedGreenwaldMetricCandidate:
    """One unified SEC observation offered for explicit metric review."""

    evidence: SecFinancialEvidence
    metric: str | None
    status: MetricMappingStatus
    mapping: SecGreenwaldMetricDefinition | None
    taxonomy_concept_qnames: tuple[str, ...]
    taxonomy_source_urls: tuple[str, ...]
    warnings: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class SecUnifiedGreenwaldMetricDiscoveryCandidate:
    """Taxonomy-label lead for analyst review, never an accepted mapping."""

    evidence: SecFinancialEvidence
    proposed_metric: str
    taxonomy_concept_qname: str
    taxonomy_label: str
    taxonomy_label_source_url: str
    period_type: str | None
    warning: str


@dataclass(frozen=True, slots=True)
class SecUnifiedGreenwaldMetricCandidateReview:
    """Source-preserving metric review across all unified SEC source families."""

    candidates: tuple[SecUnifiedGreenwaldMetricCandidate, ...]
    warnings: tuple[str, ...]
    discovery_candidates: tuple[
        SecUnifiedGreenwaldMetricDiscoveryCandidate, ...
    ] = ()


def _local_name(concept: str) -> str:
    if concept.startswith("{") and "}" in concept:
        return concept.split("}", 1)[1]
    return concept.rsplit(":", 1)[-1]


def _expanded_namespace(concept: str) -> str | None:
    if concept.startswith("{") and "}" in concept:
        return concept[1:].split("}", 1)[0]
    return None


def _definition_for_evidence(
    evidence: SecFinancialEvidence,
    definitions: tuple[SecGreenwaldMetricDefinition, ...],
) -> SecGreenwaldMetricDefinition | None:
    local_name = _local_name(evidence.concept)
    namespace = _expanded_namespace(evidence.concept)
    taxonomy = (evidence.taxonomy or "").split("/", 1)[0].casefold()
    matches = []
    for definition in definitions:
        if definition.tag != local_name:
            continue
        if taxonomy and definition.taxonomy.casefold() == taxonomy:
            matches.append(definition)
        elif namespace is not None and definition.namespace_uri == namespace:
            matches.append(definition)
        elif (
            namespace is not None
            and definition.taxonomy.casefold() == "us-gaap"
            and "fasb.org/us-gaap/" in namespace
        ):
            matches.append(definition)
    return matches[0] if len(matches) == 1 else None


def _taxonomy_concepts(
    evidence: SecFinancialEvidence,
    taxonomy: TaxonomyData | None,
) -> tuple[tuple[str, ...], tuple[str, ...]]:
    if taxonomy is None:
        return (), ()
    local_name = _local_name(evidence.concept)
    expanded = _expanded_namespace(evidence.concept)
    concepts = tuple(
        item
        for item in taxonomy.concepts
        if item.name == local_name
        and (expanded is None or item.qname == evidence.concept)
    )
    return (
        tuple(sorted({item.qname for item in concepts})),
        tuple(
            sorted({item.source_url for item in concepts if item.source_url})
        ),
    )


def _period_type(
    evidence: SecFinancialEvidence,
    taxonomy_period_type: str | None,
) -> str | None:
    if evidence.period_forever is True:
        return None
    if evidence.period_instant is not None:
        return "instant"
    if evidence.period_start is not None and evidence.period_end is not None:
        return "duration"
    # Notes extraction preserves a period-end date but does not currently
    # carry an explicit instant field. Taxonomy periodType is the authority
    # for interpreting an end-only observation as an instant.
    if (
        evidence.period_start is None
        and evidence.period_end is not None
        and taxonomy_period_type == "instant"
    ):
        return "instant"
    return None


def map_sec_unified_greenwald_metric_candidates(
    index: SecUnifiedFinancialEvidenceIndex,
    *,
    taxonomies_by_accession: dict[str, TaxonomyData] | None = None,
    definitions: tuple[SecGreenwaldMetricDefinition, ...] = (
        DEFAULT_METRIC_DEFINITIONS
    ),
) -> SecUnifiedGreenwaldMetricCandidateReview:
    """Map exact known concepts from every unified SEC source family.

    Taxonomy validation is scoped to the exact accession. Inline/native XBRL
    expanded QNames are checked against the accession DTS; Company Facts and
    note concepts are resolved by exact local name only when unambiguous.
    Unresolved contexts, units and dimensions remain on the source evidence.
    """
    definition_keys = [
        (item.taxonomy.casefold(), item.tag) for item in definitions
    ]
    if len(definition_keys) != len(set(definition_keys)):
        raise ValueError(
            "Metric definitions must not repeat an exact taxonomy/tag pair"
        )
    taxonomies = taxonomies_by_accession or {}
    candidates: list[SecUnifiedGreenwaldMetricCandidate] = []
    discovery_candidates: list[SecUnifiedGreenwaldMetricDiscoveryCandidate] = []
    warnings = list(index.warnings)

    for evidence in index.evidence:
        mapping = _definition_for_evidence(evidence, definitions)
        taxonomy = (
            taxonomies.get(evidence.accession_number)
            if evidence.accession_number is not None
            else None
        )
        qnames, source_urls = _taxonomy_concepts(evidence, taxonomy)
        if mapping is None and taxonomy is not None and len(qnames) == 1:
            concept_qname = next(iter(qnames), None)
            concept = next(
                (
                    item
                    for item in taxonomy.concepts
                    if concept_qname is not None and item.qname == concept_qname
                ),
                None,
            )
            if concept is not None and concept_qname is not None:
                for label in taxonomy.labels:
                    if (
                        label.concept_qname != concept_qname
                        or label.language not in {None, "en", "en-US"}
                        or not label.text.strip()
                    ):
                        continue
                    matches = [
                        metric
                        for metric, pattern in _DISCOVERY_LABEL_PATTERNS
                        if pattern.search(label.text)
                    ]
                    if len(matches) == 1:
                        discovery_candidates.append(
                            SecUnifiedGreenwaldMetricDiscoveryCandidate(
                                evidence=evidence,
                                proposed_metric=matches[0],
                                taxonomy_concept_qname=concept_qname,
                                taxonomy_label=label.text,
                                taxonomy_label_source_url=label.source_url,
                                period_type=(
                                    concept.period_type
                                    if concept.period_type
                                    in {"instant", "duration"}
                                    else None
                                ),
                                warning=(
                                    "Taxonomy-label discovery only: this is not "
                                    "an explicit mapping, canonical fact selection, "
                                    "or accounting conclusion. Confirm concept "
                                    "definition, periodType, dimensions, unit, "
                                    "context and filing presentation before use."
                                ),
                            )
                        )
        local_warnings: list[str] = []
        if mapping is None:
            status: MetricMappingStatus = "unmapped"
            local_warnings.append(
                "No unique explicit taxonomy/concept mapping exists; the "
                "observation remains unmapped and labels are not used to infer a metric."
            )
        elif taxonomy is None:
            status = "taxonomy_not_supplied"
            local_warnings.append(
                "No accession-matched taxonomy DTS was supplied; the explicit "
                "mapping remains provisional pending concept validation."
            )
        elif not qnames:
            status = "taxonomy_concept_not_found"
            local_warnings.append(
                "The concept was not found in the accession-matched taxonomy DTS."
            )
        elif len(qnames) > 1:
            status = "taxonomy_concept_ambiguous"
            local_warnings.append(
                "Multiple taxonomy QNames match this local concept name."
            )
        else:
            concept = next(
                (item for item in taxonomy.concepts if item.qname in qnames),
                None,
            )
            if concept is None:
                status = "taxonomy_concept_not_found"
                local_warnings.append(
                    "The matched taxonomy QName has no corresponding concept record."
                )
            else:
                namespace_status = _mapping_namespace_status(
                    mapping, concept.qname
                )
                actual_period = _period_type(evidence, concept.period_type)
                if namespace_status is not None:
                    status = namespace_status
                    local_warnings.append(
                        "The taxonomy concept namespace does not verify the explicit mapping."
                    )
                elif actual_period is None:
                    status = "period_type_unavailable"
                    local_warnings.append(
                        "A resolved instant or duration context is required; forever "
                        "or unresolved periods are not assigned a metric period type."
                    )
                elif (
                    concept.period_type not in {"instant", "duration"}
                    or concept.period_type != mapping.period_type
                    or actual_period != mapping.period_type
                ):
                    status = (
                        "period_type_unavailable"
                        if concept.period_type not in {"instant", "duration"}
                        else "period_type_mismatch"
                    )
                    local_warnings.append(
                        "Fact context period type does not agree with the explicit "
                        "metric definition and taxonomy concept periodType."
                    )
                else:
                    status = "mapped"

        candidates.append(
            SecUnifiedGreenwaldMetricCandidate(
                evidence=evidence,
                metric=mapping.metric if mapping is not None else None,
                status=status,
                mapping=mapping,
                taxonomy_concept_qnames=qnames,
                taxonomy_source_urls=source_urls,
                warnings=tuple(local_warnings),
            )
        )
        warnings.extend(local_warnings)

    if not index.evidence:
        warnings.append(
            "No unified SEC observations were supplied; metric coverage is "
            "unknown, not zero or evidence that metrics are absent."
        )
    unmapped_count = sum(item.status == "unmapped" for item in candidates)
    if unmapped_count:
        warnings.append(
            f"{unmapped_count} unified SEC observations have no unique explicit "
            "metric mapping and remain available for review."
        )
    if discovery_candidates:
        warnings.append(
            f"{len(discovery_candidates)} taxonomy-label discovery leads are "
            "available for review only; none is promoted to an explicit mapping."
        )
    return SecUnifiedGreenwaldMetricCandidateReview(
        candidates=tuple(candidates),
        warnings=tuple(dict.fromkeys(warnings)),
        discovery_candidates=tuple(discovery_candidates),
    )


__all__ = [
    "SecUnifiedGreenwaldMetricCandidate",
    "SecUnifiedGreenwaldMetricCandidateReview",
    "SecUnifiedGreenwaldMetricDiscoveryCandidate",
    "map_sec_unified_greenwald_metric_candidates",
]
