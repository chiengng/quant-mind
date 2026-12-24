"""Explicit-evidence segment revenue mix concentration analysis.

Segment labels and revenue shares are supplied as sourced analyst assumptions.
The model never infers segment economics or completeness from taxonomy labels.
"""
from datetime import datetime
from decimal import Decimal, InvalidOperation
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from quantmind.knowledge.greenwald import GreenwaldAnalystAssumption

_ZERO = Decimal("0")
_ONE = Decimal("1")
_RATIO_UNITS = {"1", "ratio", "dimensionless"}


def _value(assumption: GreenwaldAnalystAssumption) -> Decimal:
    try:
        value = Decimal(assumption.value)
    except InvalidOperation as exc:
        raise ValueError(\n            f"segment share {assumption.name!r} must be numeric"\n        ) from exc
    if not value.is_finite():
        raise ValueError(f"segment share {assumption.name!r} must be finite")
    return value


class GreenwaldSegmentMixAnalysis(BaseModel):
    """Concentration metrics, available only for an explicitly complete mix."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    item_type: Literal["greenwald_segment_mix_analysis"] = (\n        "greenwald_segment_mix_analysis"\n    )
    as_of: datetime
    segment_revenue_shares: tuple[GreenwaldAnalystAssumption, ...] = Field(\n        min_length=1\n    )
    revenue_coverage_confirmed: bool
    disclosed_revenue_share: Decimal
    concentration_index: Decimal | None
    effective_segment_count: Decimal | None
    largest_segment_share: Decimal
    concentration_status: Literal["complete", "incomplete"]

    @model_validator(mode="after")
    def validate_mix(self) -> "GreenwaldSegmentMixAnalysis":
        names = [\n            item.name.strip().casefold() for item in self.segment_revenue_shares\n        ]
        if any(not name for name in names) or len(set(names)) != len(names):
            raise ValueError("segment names must be nonblank and unique")
        if any(\n            item.as_of != self.as_of for item in self.segment_revenue_shares\n        ):
            raise ValueError("all segment shares must use the same cutoff")
        for item in self.segment_revenue_shares:
            if (item.unit or "").strip().casefold() not in _RATIO_UNITS:
                raise ValueError(\n                    "segment revenue shares must be dimensionless ratios"\n                )
        shares = tuple(_value(item) for item in self.segment_revenue_shares)
        if any(value <= _ZERO or value > _ONE for value in shares):
            raise ValueError(\n                "each segment revenue share must be greater than zero and at most one"\n            )
        total = sum(shares, _ZERO)
        if total > _ONE:
            raise ValueError(\n                "disclosed segment revenue shares cannot exceed 100%"\n            )
        largest = max(shares)
        complete = self.revenue_coverage_confirmed and total == _ONE
        expected_index = (\n            sum((value * value for value in shares), _ZERO)\n            if complete\n            else None\n        )
        expected_count = (\n            _ONE / expected_index if expected_index is not None else None\n        )
        expected_status = "complete" if complete else "incomplete"
        if self.disclosed_revenue_share != total:
            raise ValueError(\n                "disclosed_revenue_share does not match supplied segment shares"\n            )
        if self.largest_segment_share != largest:
            raise ValueError(\n                "largest_segment_share does not match supplied segment shares"\n            )
        if self.concentration_index != expected_index:
            raise ValueError(\n                "concentration_index requires a confirmed complete revenue mix"\n            )
        if self.effective_segment_count != expected_count:
            raise ValueError(\n                "effective_segment_count does not match the complete revenue mix"\n            )
        if self.concentration_status != expected_status:
            raise ValueError(\n                "concentration_status does not match revenue coverage"\n            )
        return self


def build_greenwald_segment_mix_analysis(
    *,
    as_of: datetime,
    segment_revenue_shares: tuple[GreenwaldAnalystAssumption, ...],
    revenue_coverage_confirmed: bool,
) -> GreenwaldSegmentMixAnalysis:
    """Calculate revenue concentration without inferring missing segment shares.

    Shares must be separate, sourced, cutoff-matched dimensionless assumptions.
    HHI and its reciprocal are emitted only when the analyst explicitly confirms
    complete segment revenue coverage and the shares sum exactly to one.
    """
    shares = tuple(_value(item) for item in segment_revenue_shares)
    if not shares:
        raise ValueError("at least one segment revenue share is required")
    total = sum(shares, _ZERO)
    if total > _ONE:
        raise ValueError(\n            "disclosed segment revenue shares cannot exceed 100%"\n        )
    complete = revenue_coverage_confirmed and total == _ONE
    index = (\n        sum((value * value for value in shares), _ZERO) if complete else None\n    )
    return GreenwaldSegmentMixAnalysis(
        as_of=as_of,
        segment_revenue_shares=segment_revenue_shares,
        revenue_coverage_confirmed=revenue_coverage_confirmed,
        disclosed_revenue_share=total,
        concentration_index=index,
        effective_segment_count=_ONE / index if index is not None else None,
        largest_segment_share=max(shares),
        concentration_status="complete" if complete else "incomplete",
    )


__all__ = [\n    "GreenwaldSegmentMixAnalysis",\n    "build_greenwald_segment_mix_analysis",\n]
