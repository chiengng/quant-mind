"""Reported gross and operating margin review from exact SEC fact contexts."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from typing import Literal

from quantmind.preprocess.sec_greenwald_metric_candidates import (
    SecGreenwaldMetricCandidateReview,
)

MarginMetric = Literal["gross_profit_margin", "operating_margin"]
MarginObservationStatus = Literal["computed", "non_positive_revenue"]
MarginContextStatus = Literal[
    "single_candidate",
    "consistent_candidates",
    "conflict",
    "non_positive_revenue",
]


@dataclass(frozen=True, slots=True)
class SecGreenwaldMarginObservation:
    """One exact-context margin candidate with original metric indices."""

    cik: str
    accession_number: str
    period_start: date
    period_end: date
    unit: str
    metric: MarginMetric
    numerator_candidate_index: int
    revenue_candidate_index: int
    numerator: Decimal
    revenue: Decimal
    margin: Decimal | None
    status: MarginObservationStatus
    numerator_mapping_status: str
    revenue_mapping_status: str


@dataclass(frozen=True, slots=True)
class SecGreenwaldMarginContext:
    """All competing margin observations for one filing and period."""

    cik: str
    accession_number: str
    period_start: date
    period_end: date
    unit: str
    metric: MarginMetric
    observations: tuple[SecGreenwaldMarginObservation, ...]
    status: MarginContextStatus


@dataclass(frozen=True, slots=True)
class SecGreenwaldMarginReview:
    """Reported margin diagnostics; no earnings normalization is performed."""

    contexts: tuple[SecGreenwaldMarginContext, ...]
    warnings: tuple[str, ...]
    unmatched_candidate_indices: tuple[int, ...]


def build_sec_greenwald_margin_review(
    metric_candidates: SecGreenwaldMetricCandidateReview | None,
) -> SecGreenwaldMarginReview:
    """Pair margin numerators with revenue on exact filing, period and unit."""
    if metric_candidates is None:
        return SecGreenwaldMarginReview(
            contexts=(),
            warnings=(
                "No metric candidate review was supplied; reported margin "
                "coverage is unknown, not zero.",
            ),
            unmatched_candidate_indices=(),
        )

    numerators: dict[
        tuple[str, str, date, date, str, MarginMetric], list[int]
    ] = {}
    revenues: dict[tuple[str, str, date, date, str], list[int]] = {}
    unmatched: list[int] = []
    warnings = list(metric_candidates.warnings)

    for index, candidate in enumerate(metric_candidates.candidates):
        metric = candidate.metric
        if metric not in {
            "gross_profit",
            "operating_income",
            "revenue",
        }:
            continue
        fact = candidate.fact
        if fact.start is None or not fact.accession_number:
            unmatched.append(index)
            warnings.append(
                f"{metric} candidate {index} lacks duration or accession "
                "metadata and cannot support a filing-scoped margin."
            )
            continue
        context = (
            fact.cik,
            fact.accession_number,
            fact.start,
            fact.end,
            fact.unit,
        )
        if metric == "revenue":
            revenues.setdefault(context, []).append(index)
        else:
            margin_metric: MarginMetric = (
                "gross_profit_margin"
                if metric == "gross_profit"
                else "operating_margin"
            )
            numerators.setdefault((*context, margin_metric), []).append(index)

    contexts: list[SecGreenwaldMarginContext] = []
    for key in sorted(numerators):
        cik, accession, start, end, unit, metric = key
        revenue_indices = revenues.get((cik, accession, start, end, unit), [])
        numerator_indices = numerators[key]
        if not revenue_indices:
            unmatched.extend(numerator_indices)
            warnings.append(
                f"{metric} candidates for accession {accession} period "
                f"{start} to {end} have no exact-context revenue counterpart."
            )
            continue

        observations: list[SecGreenwaldMarginObservation] = []
        for numerator_index in numerator_indices:
            numerator_candidate = metric_candidates.candidates[numerator_index]
            for revenue_index in revenue_indices:
                revenue_candidate = metric_candidates.candidates[revenue_index]
                revenue = revenue_candidate.fact.value
                numerator = numerator_candidate.fact.value
                if revenue <= 0:
                    margin = None
                    status: MarginObservationStatus = "non_positive_revenue"
                else:
                    margin = numerator / revenue
                    status = "computed"
                observations.append(
                    SecGreenwaldMarginObservation(
                        cik=cik,
                        accession_number=accession,
                        period_start=start,
                        period_end=end,
                        unit=unit,
                        metric=metric,
                        numerator_candidate_index=numerator_index,
                        revenue_candidate_index=revenue_index,
                        numerator=numerator,
                        revenue=revenue,
                        margin=margin,
                        status=status,
                        numerator_mapping_status=numerator_candidate.status,
                        revenue_mapping_status=revenue_candidate.status,
                    )
                )

        values = {
            item.margin for item in observations if item.margin is not None
        }
        if len(values) > 1:
            context_status: MarginContextStatus = "conflict"
            warnings.append(
                f"{metric} for accession {accession} period {start} to {end} "
                "has competing results; none was selected."
            )
        elif any(
            item.status == "non_positive_revenue" for item in observations
        ):
            context_status = "non_positive_revenue"
            warnings.append(
                f"{metric} for accession {accession} period {start} to {end} "
                "has a non-positive revenue denominator; affected margins "
                "were omitted."
            )
        elif len(observations) > 1:
            context_status = "consistent_candidates"
        else:
            context_status = "single_candidate"
        if any(
            item.numerator_mapping_status != "mapped"
            or item.revenue_mapping_status != "mapped"
            for item in observations
        ):
            warnings.append(
                f"{metric} for accession {accession} period {start} to {end} "
                "includes provisional taxonomy candidates."
            )
        contexts.append(
            SecGreenwaldMarginContext(
                cik=cik,
                accession_number=accession,
                period_start=start,
                period_end=end,
                unit=unit,
                metric=metric,
                observations=tuple(observations),
                status=context_status,
            )
        )

    if not contexts and not warnings:
        warnings.append(
            "No exact filing-scoped margin pairs were observed; coverage is "
            "unknown, not zero."
        )
    return SecGreenwaldMarginReview(
        contexts=tuple(contexts),
        warnings=tuple(dict.fromkeys(warnings)),
        unmatched_candidate_indices=tuple(sorted(set(unmatched))),
    )


__all__ = [
    "MarginContextStatus",
    "MarginMetric",
    "MarginObservationStatus",
    "SecGreenwaldMarginContext",
    "SecGreenwaldMarginObservation",
    "SecGreenwaldMarginReview",
    "build_sec_greenwald_margin_review",
]
