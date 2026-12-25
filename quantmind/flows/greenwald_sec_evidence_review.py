"""End-to-end review of unified SEC evidence for Greenwald metrics."""

from __future__ import annotations

from dataclasses import dataclass

from quantmind.flows.greenwald_sec_evidence_adapter import (
    GreenwaldEvidenceAdapterExclusion,
    adapt_sec_metric_candidates_for_greenwald_comparison,
)
from quantmind.knowledge.greenwald_evidence_comparison import (
    GreenwaldEvidenceComparison,
    GreenwaldEvidenceObservation,
    compare_greenwald_evidence,
)
from quantmind.preprocess.sec_greenwald_metric_candidates import (
    SecGreenwaldMetricDefinition,
)
from quantmind.preprocess.sec_greenwald_metric_candidates_unified import (
    SecUnifiedGreenwaldMetricCandidateReview,
    map_sec_unified_greenwald_metric_candidates,
)
from quantmind.preprocess.sec_taxonomy import TaxonomyData
from quantmind.preprocess.sec_unified_financial_evidence import (
    SecUnifiedFinancialEvidenceIndex,
)


@dataclass(frozen=True, slots=True)
class SecGreenwaldEvidenceReview:
    """Metric candidates, comparable observations, conflicts and exclusions."""

    metric_review: SecUnifiedGreenwaldMetricCandidateReview
    observations: tuple[GreenwaldEvidenceObservation, ...]
    comparisons: tuple[GreenwaldEvidenceComparison, ...]
    exclusions: tuple[GreenwaldEvidenceAdapterExclusion, ...]
    warnings: tuple[str, ...]


def review_sec_unified_evidence_for_greenwald(
    index: SecUnifiedFinancialEvidenceIndex,
    *,
    taxonomies_by_accession: dict[str, TaxonomyData] | None = None,
    definitions: tuple[SecGreenwaldMetricDefinition, ...] | None = None,
) -> SecGreenwaldEvidenceReview:
    """Map, validate and compare unified SEC observations without selecting values.

    Only explicitly mapped facts with verified accession taxonomy, numeric
    values, units and period/dimension context enter pairwise comparisons.
    Conflicts remain review findings; no source is ranked or selected.
    """
    if definitions is None:
        metric_review = map_sec_unified_greenwald_metric_candidates(
            index, taxonomies_by_accession=taxonomies_by_accession
        )
    else:
        metric_review = map_sec_unified_greenwald_metric_candidates(
            index,
            taxonomies_by_accession=taxonomies_by_accession,
            definitions=definitions,
        )
    adapted = adapt_sec_metric_candidates_for_greenwald_comparison(
        metric_review
    )
    comparisons = compare_greenwald_evidence(list(adapted.observations))
    warnings = tuple(
        dict.fromkeys((*metric_review.warnings, *adapted.warnings))
    )
    return SecGreenwaldEvidenceReview(
        metric_review=metric_review,
        observations=adapted.observations,
        comparisons=tuple(comparisons),
        exclusions=adapted.exclusions,
        warnings=warnings,
    )


__all__ = [
    "SecGreenwaldEvidenceReview",
    "review_sec_unified_evidence_for_greenwald",
]
