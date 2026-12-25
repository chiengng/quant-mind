"""Compare and retain evidence review alongside normalized Greenwald inputs."""

from pydantic import BaseModel, ConfigDict, Field, model_validator

from quantmind.knowledge.greenwald import GreenwaldAccountingNormalization
from quantmind.knowledge.greenwald_evidence_comparison import (
    GreenwaldEvidenceComparison,
    GreenwaldEvidenceObservation,
    compare_greenwald_evidence,
)


class GreenwaldEvidenceReview(BaseModel):
    """Normalization plus its explicit source-period comparison results."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    normalization: GreenwaldAccountingNormalization
    observations: list[GreenwaldEvidenceObservation] = Field(min_length=1)
    comparisons: list[GreenwaldEvidenceComparison] = Field(default_factory=list)
    unresolved_comparison_ids: list[str] = Field(default_factory=list)

    @model_validator(mode="after")
    def validate_review_lineage(self) -> "GreenwaldEvidenceReview":
        """Ensure every comparison resolves to attached normalization evidence."""
        observation_ids = {item.evidence_id for item in self.observations}
        if len(observation_ids) != len(self.observations):
            raise ValueError("review observation evidence IDs must be unique")
        attached_ids = {
            item.evidence_id for item in self.normalization.evidence
        }
        missing = observation_ids - attached_ids
        if missing:
            raise ValueError(
                "review observations reference evidence not attached to "
                f"the normalization: {sorted(missing)}"
            )
        expected_comparisons = compare_greenwald_evidence(self.observations)
        if self.comparisons != expected_comparisons:
            raise ValueError(
                "review comparisons must match the attached observations"
            )
        comparison_ids = [item.comparison_id for item in self.comparisons]
        if len(comparison_ids) != len(set(comparison_ids)):
            raise ValueError("review comparison IDs must be unique")
        for comparison in self.comparisons:
            if not {
                comparison.left_evidence_id,
                comparison.right_evidence_id,
            }.issubset(observation_ids):
                raise ValueError(
                    "comparison references observations outside the review"
                )
        if len(self.unresolved_comparison_ids) != len(
            set(self.unresolved_comparison_ids)
        ):
            raise ValueError("unresolved_comparison_ids must be unique")
        if self.unresolved_comparison_ids != (
            self.normalization.unresolved_comparison_ids
        ):
            raise ValueError(
                "review and normalization unresolved comparison IDs must match"
            )
        required_unresolved_ids = {
            item.comparison_id
            for item in self.comparisons
            if item.status in {"conflict", "not_comparable"}
        }
        missing_unresolved_ids = required_unresolved_ids - set(
            self.unresolved_comparison_ids
        )
        if missing_unresolved_ids:
            raise ValueError(
                "unresolved_comparison_ids must include every conflict or "
                f"non-comparable comparison: {sorted(missing_unresolved_ids)}"
            )
        return self


def build_greenwald_evidence_review(
    normalization: GreenwaldAccountingNormalization,
    observations: list[GreenwaldEvidenceObservation],
) -> GreenwaldEvidenceReview:
    """Compare attached SEC observations and carry open conflicts into review.

    Same-period conflicts and non-comparable periods remain unresolved.
    Consistent observations and non-overlapping period changes are retained as
    review results but do not become unresolved source conflicts.
    """
    attached_ids = {item.evidence_id for item in normalization.evidence}
    observation_ids = {item.evidence_id for item in observations}
    missing = observation_ids - attached_ids
    if missing:
        raise ValueError(
            "review observations reference evidence not attached to "
            f"the normalization: {sorted(missing)}"
        )

    comparisons = compare_greenwald_evidence(observations)
    unresolved = list(normalization.unresolved_comparison_ids)
    unresolved.extend(
        item.comparison_id
        for item in comparisons
        if item.status in {"conflict", "not_comparable"}
    )
    unresolved_ids = list(dict.fromkeys(unresolved))
    reviewed_normalization = normalization.model_copy(
        update={"unresolved_comparison_ids": unresolved_ids}
    )
    return GreenwaldEvidenceReview(
        normalization=reviewed_normalization,
        observations=observations,
        comparisons=comparisons,
        unresolved_comparison_ids=unresolved_ids,
    )
