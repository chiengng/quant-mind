"""Tests for explicit-evidence segment revenue mix concentration."""

import datetime
from decimal import Decimal

import pytest
from pydantic import ValidationError

from quantmind.knowledge._base import SourceRef
from quantmind.knowledge.greenwald import GreenwaldAnalystAssumption
from quantmind.knowledge.greenwald_segment_mix import (
    GreenwaldSegmentMixAnalysis,
    build_greenwald_segment_mix_analysis,
)

AS_OF = datetime.datetime(2026, 12, 24, tzinfo=datetime.timezone.utc)


def assumption(name: str, value: str) -> GreenwaldAnalystAssumption:
    return GreenwaldAnalystAssumption(
        name=name,
        value=value,
        unit="ratio",
        rationale="Explicit segment revenue share for review.",
        as_of=AS_OF,
        source=SourceRef(kind="manual", uri=f"research://segment-mix/{name}"),
    )


def test_complete_mix_calculates_hhi_and_effective_segment_count():
    result = build_greenwald_segment_mix_analysis(
        as_of=AS_OF,
        segment_revenue_shares=(
            assumption("North America", "0.6"),
            assumption("Europe", "0.3"),
            assumption("Asia Pacific", "0.1"),
        ),
        revenue_coverage_confirmed=True,
    )
    assert result.concentration_index == Decimal("0.46")
    assert result.effective_segment_count == Decimal(1) / Decimal("0.46")
    assert result.largest_segment_share == Decimal("0.6")
    assert result.concentration_status == "complete"


def test_incomplete_or_unconfirmed_mix_does_not_claim_concentration():
    for confirmed, shares in (
        (True, (assumption("North America", "0.6"),)),
        (
            False,
            (assumption("North America", "0.6"), assumption("Europe", "0.4")),
        ),
    ):
        result = build_greenwald_segment_mix_analysis(
            as_of=AS_OF,
            segment_revenue_shares=shares,
            revenue_coverage_confirmed=confirmed,
        )
        assert result.concentration_index is None
        assert result.effective_segment_count is None
        assert result.concentration_status == "incomplete"


def test_rejects_overlapping_or_invalid_shares_and_mismatched_cutoffs():
    with pytest.raises(ValueError, match="cannot exceed 100%"):
        build_greenwald_segment_mix_analysis(
            as_of=AS_OF,
            segment_revenue_shares=(
                assumption("A", "0.7"),
                assumption("B", "0.4"),
            ),
            revenue_coverage_confirmed=True,
        )
    stale = GreenwaldAnalystAssumption(
        name="B",
        value="0.4",
        unit="ratio",
        rationale="Stale input.",
        as_of=datetime.datetime(2025, 12, 24, tzinfo=datetime.timezone.utc),
        source=SourceRef(kind="manual", uri="research://stale-segment"),
    )
    with pytest.raises(ValueError, match="same cutoff"):
        build_greenwald_segment_mix_analysis(
            as_of=AS_OF,
            segment_revenue_shares=(assumption("A", "0.6"), stale),
            revenue_coverage_confirmed=False,
        )


def test_output_rejects_tampered_concentration():
    result = build_greenwald_segment_mix_analysis(
        as_of=AS_OF,
        segment_revenue_shares=(assumption("A", "0.5"), assumption("B", "0.5")),
        revenue_coverage_confirmed=True,
    )
    with pytest.raises(ValidationError):
        GreenwaldSegmentMixAnalysis.model_validate(
            {**result.model_dump(), "concentration_index": Decimal("0.9")}
        )
