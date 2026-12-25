"""Compare Greenwald evidence observations without false contradiction claims."""

from datetime import date, datetime
from decimal import Decimal
from itertools import combinations
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator


class GreenwaldEvidenceObservation(BaseModel):
    """One value observed for a named metric and explicit reporting period."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    evidence_id: str = Field(min_length=1)
    metric_name: str = Field(min_length=1)
    value: Decimal
    unit: str = Field(min_length=1)
    period_kind: Literal["instant", "duration", "forever"]
    period_start: date | None
    period_end: date | None
    source_family: str = Field(min_length=1)
    accession: str | None = None
    filed_at: datetime | None = None
    dimensions: tuple[tuple[str, str, str], ...] = ()
    dimension_identity: tuple[tuple[str, str], ...] | None = None

    @model_validator(mode="after")
    def validate_finite_value(self) -> "GreenwaldEvidenceObservation":
        if not self.value.is_finite():
            raise ValueError("value must be finite")
        return self

    @model_validator(mode="after")
    def validate_identity_fields(self) -> "GreenwaldEvidenceObservation":
        for field_name in (
            "evidence_id",
            "metric_name",
            "unit",
            "source_family",
        ):
            if not getattr(self, field_name).strip():
                raise ValueError(f"{field_name} must not be blank")
        if self.accession is not None and not self.accession.strip():
            raise ValueError("accession must not be blank when supplied")
        return self

    @model_validator(mode="after")
    def validate_period(self) -> "GreenwaldEvidenceObservation":
        """Ensure reporting period boundaries agree with period kind."""
        if self.period_kind == "forever":
            if self.period_start is not None or self.period_end is not None:
                raise ValueError(
                    "forever observations must not have start or end dates"
                )
        else:
            if self.period_start is None or self.period_end is None:
                raise ValueError(
                    "instant and duration observations require start and end dates"
                )
            if self.period_end < self.period_start:
                raise ValueError("period_end must not precede period_start")
            if (
                self.period_kind == "instant"
                and self.period_start != self.period_end
            ):
                raise ValueError(
                    "instant observations require identical period dates"
                )
        dimension_axes: set[str] = set()
        for axis, member, _label in self.dimensions:
            normalized_axis = axis.strip()
            if not normalized_axis or not member.strip():
                raise ValueError("dimension axes and members must not be blank")
            if normalized_axis in dimension_axes:
                raise ValueError(
                    "dimension contexts must contain at most one member per axis"
                )
            dimension_axes.add(normalized_axis)
        if self.dimension_identity is not None:
            if len(self.dimension_identity) != len(self.dimensions):
                raise ValueError(
                    "dimension_identity must align with the supplied dimensions"
                )
            identity_axes: set[str] = set()
            for axis, member in self.dimension_identity:
                if not axis.strip() or not member.strip():
                    raise ValueError(
                        "dimension identity axes and members must not be blank"
                    )
                if axis.strip() in identity_axes:
                    raise ValueError(
                        "dimension identity must contain at most one member per axis"
                    )
                identity_axes.add(axis.strip())
        return self


def _dimension_context(
    dimensions: tuple[tuple[str, str, str], ...],
    identity: tuple[tuple[str, str], ...] | None,
) -> tuple[tuple[str, str], ...]:
    """Return canonical dimensional identity, excluding display labels."""
    values = (
        identity
        if identity is not None
        else tuple((axis, member) for axis, member, _ in dimensions)
    )
    return tuple(
        sorted((axis.strip(), member.strip()) for axis, member in values)
    )


class GreenwaldEvidenceComparison(BaseModel):
    """Pairwise evidence comparison with conflict and period change separated."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    @model_validator(mode="after")
    def validate_identity_fields(self) -> "GreenwaldEvidenceComparison":
        for field_name in (
            "comparison_id",
            "metric_name",
            "unit",
            "left_evidence_id",
            "right_evidence_id",
            "explanation",
        ):
            if not getattr(self, field_name).strip():
                raise ValueError(f"{field_name} must not be blank")
        if self.left_evidence_id == self.right_evidence_id:
            raise ValueError("comparison evidence IDs must be distinct")
        return self

    comparison_id: str = Field(min_length=1)
    metric_name: str = Field(min_length=1)
    unit: str = Field(min_length=1)
    dimensions: tuple[tuple[str, str, str], ...] = ()
    left_evidence_id: str = Field(min_length=1)
    right_evidence_id: str = Field(min_length=1)
    status: Literal["consistent", "conflict", "period_change", "not_comparable"]
    value_delta: Decimal | None = None
    percentage_change: Decimal | None = None
    explanation: str = Field(min_length=1)

    @model_validator(mode="after")
    def validate_finite_changes(self) -> "GreenwaldEvidenceComparison":
        for field_name in ("value_delta", "percentage_change"):
            value = getattr(self, field_name)
            if value is not None and not value.is_finite():
                raise ValueError(f"{field_name} must be finite")
        return self


def compare_greenwald_evidence(
    observations: list[GreenwaldEvidenceObservation],
) -> list[GreenwaldEvidenceComparison]:
    """Compare same-metric, same-unit, same-dimension observations pairwise.

    Dimension sets are compared order-independently; different dimensional
    contexts are excluded rather than misclassified as conflicts. Different
    values for the same exact reporting period are conflicts.
    Different non-overlapping periods are period changes, never contradictions
    by themselves. Partially overlapping duration periods are marked
    not_comparable. Different units or metric names are not compared.
    """
    evidence_ids = [item.evidence_id for item in observations]
    if len(evidence_ids) != len(set(evidence_ids)):
        raise ValueError("observation evidence_id values must be unique")

    results: list[GreenwaldEvidenceComparison] = []
    for left, right in combinations(observations, 2):
        if (
            left.metric_name != right.metric_name
            or left.unit != right.unit
            or (left.dimension_identity is None)
            != (right.dimension_identity is None)
            or _dimension_context(left.dimensions, left.dimension_identity)
            != _dimension_context(right.dimensions, right.dimension_identity)
        ):
            continue

        same_period = left.period_kind == right.period_kind and (
            left.period_kind == "forever"
            or (
                left.period_start == right.period_start
                and left.period_end == right.period_end
            )
        )
        delta = right.value - left.value
        percentage_change = (
            delta / abs(left.value) * Decimal("100")
            if left.value != 0
            else None
        )

        if same_period:
            status = "consistent" if delta == 0 else "conflict"
            explanation = (
                "Values agree for the same metric, unit, dimensions and "
                "reporting period."
                if delta == 0
                else "Different values were reported for the same metric, "
                "unit, dimensions and "
                "reporting period; source selection or restatement "
                "review is required."
            )
        elif left.period_kind != right.period_kind:
            status = "not_comparable"
            explanation = (
                "Different XBRL period kinds cannot be compared without an "
                "explicit transformation."
            )
            delta = None
            percentage_change = None
        elif (
            left.period_kind == "duration"
            and left.period_start is not None
            and left.period_end is not None
            and right.period_start is not None
            and right.period_end is not None
            and not (
                left.period_end < right.period_start
                or right.period_end < left.period_start
            )
        ):
            status = "not_comparable"
            explanation = (
                "Duration periods overlap but have different boundaries; "
                "the values are not directly comparable."
            )
            delta = None
            percentage_change = None
        else:
            status = "period_change"
            explanation = (
                "The metric is observed in different non-overlapping periods. "
                "The change is descriptive and is not classified as a conflict."
            )

        pair = sorted((left.evidence_id, right.evidence_id))
        results.append(
            GreenwaldEvidenceComparison(
                comparison_id=f"{pair[0]}::{pair[1]}",
                metric_name=left.metric_name,
                unit=left.unit,
                dimensions=tuple(sorted(left.dimensions)),
                left_evidence_id=left.evidence_id,
                right_evidence_id=right.evidence_id,
                status=status,
                value_delta=delta,
                percentage_change=percentage_change,
                explanation=explanation,
            )
        )
    return results
