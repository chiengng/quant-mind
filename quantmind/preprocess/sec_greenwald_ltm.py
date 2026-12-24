"""Conservative rolling LTM candidates from reported Q1 and discrete quarters.

All filing-version pairings are retained. The module does not resolve
amendments, select a canonical quarterly fact, annualize partial periods, or
convert units.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, timedelta
from decimal import Decimal
from itertools import product
from typing import Literal, cast

from quantmind.preprocess.sec_discrete_quarters import (
    SecDiscreteQuarterCandidate,
    SecDiscreteQuarterReview,
)
from quantmind.preprocess.sec_edgar import SecFact, classify_sec_fact_period

QuarterLabel = Literal["Q1", "Q2", "Q3", "Q4"]
QuarterObservationStatus = Literal[
    "reported", "derived", "conflicting_candidates"
]
LtmCandidateStatus = Literal["candidate", "conflicting_candidates"]
_QuarterKey = tuple[
    str,
    str,
    str,
    str,
    int,
    QuarterLabel,
    date,
    date,
]
_QUARTER_ORDER = {"Q1": 1, "Q2": 2, "Q3": 3, "Q4": 4}


@dataclass(frozen=True, slots=True)
class SecGreenwaldQuarterObservation:
    """One reported or derived quarter with original source facts retained."""

    cik: str
    taxonomy: str
    tag: str
    unit: str
    fiscal_year: int
    fiscal_period: QuarterLabel
    period_start: date
    period_end: date
    value: Decimal
    accessions: tuple[str, ...]
    status: QuarterObservationStatus
    source_facts: tuple[SecFact, ...]
    discrete_candidate: SecDiscreteQuarterCandidate | None


@dataclass(frozen=True, slots=True)
class SecGreenwaldLtmCandidate:
    """One four-quarter LTM arithmetic candidate with all source quarters."""

    cik: str
    taxonomy: str
    tag: str
    unit: str
    period_start: date
    period_end: date
    value: Decimal
    accessions: tuple[str, ...]
    status: LtmCandidateStatus
    quarters: tuple[SecGreenwaldQuarterObservation, ...]


@dataclass(frozen=True, slots=True)
class SecGreenwaldLtmReview:
    """All reported/derived quarter observations and rolling LTM candidates."""

    quarter_observations: tuple[SecGreenwaldQuarterObservation, ...]
    candidates: tuple[SecGreenwaldLtmCandidate, ...]
    warnings: tuple[str, ...]


def _reported_q1_observations(
    facts: tuple[SecFact, ...],
    warnings: list[str],
) -> list[SecGreenwaldQuarterObservation]:
    observations: list[SecGreenwaldQuarterObservation] = []
    for fact in facts:
        if fact.fiscal_period != "Q1":
            continue
        if (
            fact.start is None
            or fact.fiscal_year is None
            or not fact.accession_number
            or fact.filed is None
            or fact.form not in {"10-Q", "10-Q/A"}
        ):
            warnings.append(
                f"{fact.taxonomy}:{fact.tag} Q1 ending {fact.end.isoformat()} "
                "lacks eligible duration, fiscal-year or filing provenance."
            )
            continue
        if classify_sec_fact_period(fact).kind != "quarter_length":
            warnings.append(
                f"{fact.taxonomy}:{fact.tag} Q1 ending {fact.end.isoformat()} "
                "does not have an eligible quarter-length duration."
            )
            continue
        observations.append(
            SecGreenwaldQuarterObservation(
                cik=fact.cik,
                taxonomy=fact.taxonomy,
                tag=fact.tag,
                unit=fact.unit,
                fiscal_year=fact.fiscal_year,
                fiscal_period="Q1",
                period_start=fact.start,
                period_end=fact.end,
                value=fact.value,
                accessions=(fact.accession_number,),
                status="reported",
                source_facts=(fact,),
                discrete_candidate=None,
            )
        )
    return observations


def _derived_quarter_observations(
    review: SecDiscreteQuarterReview,
    warnings: list[str],
) -> list[SecGreenwaldQuarterObservation]:
    observations: list[SecGreenwaldQuarterObservation] = []
    for candidate in review.candidates:
        quarter_value = (
            "Q4" if candidate.fiscal_period == "FY" else candidate.fiscal_period
        )
        if quarter_value not in {"Q2", "Q3", "Q4"}:
            continue
        quarter: QuarterLabel = cast(QuarterLabel, quarter_value)
        period_start = candidate.prior_period_end + timedelta(days=1)
        duration_days = (candidate.period_end - period_start).days + 1
        if not 70 <= duration_days <= 110:
            warnings.append(
                f"{candidate.taxonomy}:{candidate.tag} {quarter} ending "
                f"{candidate.period_end.isoformat()} has an unexpected "
                "derived-quarter duration and was not used for LTM assembly."
            )
            continue
        observations.append(
            SecGreenwaldQuarterObservation(
                cik=candidate.cik,
                taxonomy=candidate.taxonomy,
                tag=candidate.tag,
                unit=candidate.unit,
                fiscal_year=candidate.fiscal_year,
                fiscal_period=quarter,
                period_start=period_start,
                period_end=candidate.period_end,
                value=candidate.discrete_value,
                accessions=tuple(
                    sorted(
                        {candidate.current_accession, candidate.prior_accession}
                    )
                ),
                status=(
                    "conflicting_candidates"
                    if candidate.status == "conflicting_candidates"
                    else "derived"
                ),
                source_facts=(candidate.current_fact, candidate.prior_fact),
                discrete_candidate=candidate,
            )
        )
    return observations


def _next_period(
    fiscal_year: int,
    fiscal_period: QuarterLabel,
) -> tuple[int, QuarterLabel]:
    if fiscal_period == "Q4":
        return fiscal_year + 1, "Q1"
    next_quarter_by_period: dict[QuarterLabel, QuarterLabel] = {
        "Q1": "Q2",
        "Q2": "Q3",
        "Q3": "Q4",
        "Q4": "Q1",
    }
    next_quarter = next_quarter_by_period[fiscal_period]
    return fiscal_year, next_quarter


def _quarter_key(
    observation: SecGreenwaldQuarterObservation,
) -> _QuarterKey:
    return (
        observation.cik,
        observation.taxonomy,
        observation.tag,
        observation.unit,
        observation.fiscal_year,
        observation.fiscal_period,
        observation.period_start,
        observation.period_end,
    )


def _ltm_windows(
    observations: tuple[SecGreenwaldQuarterObservation, ...],
) -> list[tuple[SecGreenwaldQuarterObservation, ...]]:
    grouped: dict[_QuarterKey, list[SecGreenwaldQuarterObservation]] = {}
    for observation in observations:
        grouped.setdefault(_quarter_key(observation), []).append(observation)

    keys_by_metric: dict[tuple[str, str, str, str], list[_QuarterKey]] = {}
    for key in grouped:
        metric_key = (key[0], key[1], key[2], key[3])
        keys_by_metric.setdefault(metric_key, []).append(key)

    windows: list[tuple[SecGreenwaldQuarterObservation, ...]] = []
    for _metric_key, keys in keys_by_metric.items():
        ordered_keys = sorted(
            keys,
            key=lambda key: (
                key[7],
                key[6],
                key[4],
                _QUARTER_ORDER[key[5]],
            ),
        )
        for first_key in ordered_keys:
            sequences: list[tuple[_QuarterKey, ...]] = [(first_key,)]
            for _ in range(3):
                extended: list[tuple[_QuarterKey, ...]] = []
                for sequence in sequences:
                    previous = sequence[-1]
                    next_year, next_quarter = _next_period(
                        previous[4], previous[5]
                    )
                    expected_start = previous[7] + timedelta(days=1)
                    next_keys = [
                        key
                        for key in ordered_keys
                        if key[4] == next_year
                        and key[5] == next_quarter
                        and key[6] == expected_start
                    ]
                    extended.extend((*sequence, key) for key in next_keys)
                sequences = extended
                if not sequences:
                    break
            for sequence in sequences:
                if len(sequence) != 4:
                    continue
                start = sequence[0][6]
                end = sequence[-1][7]
                total_days = (end - start).days + 1
                if not 330 <= total_days <= 400:
                    continue
                observation_groups = [grouped[key] for key in sequence]
                windows.extend(
                    tuple(combination)
                    for combination in product(*observation_groups)
                )
    return windows


def build_sec_greenwald_ltm_candidates(
    facts: tuple[SecFact, ...],
    discrete_quarters: SecDiscreteQuarterReview,
) -> SecGreenwaldLtmReview:
    """Build rolling LTM candidates from Q1 facts and derived Q2/Q3/Q4.

    Quarter sequence, fiscal-year labels, exact units and contiguous dates
    must match. Every eligible filing-version combination is retained.
    """
    warnings = list(discrete_quarters.warnings)
    observations = _reported_q1_observations(facts, warnings)
    observations.extend(
        _derived_quarter_observations(discrete_quarters, warnings)
    )
    observations.sort(
        key=lambda item: (
            item.cik,
            item.taxonomy,
            item.tag,
            item.unit,
            item.fiscal_year,
            _QUARTER_ORDER[item.fiscal_period],
            item.period_end,
            item.period_start,
            item.accessions,
        )
    )
    observation_tuple = tuple(observations)
    raw_candidates: list[SecGreenwaldLtmCandidate] = []
    for quarters in _ltm_windows(observation_tuple):
        first = quarters[0]
        last = quarters[-1]
        accessions = tuple(
            sorted(
                {
                    accession
                    for quarter in quarters
                    for accession in quarter.accessions
                }
            )
        )
        raw_candidates.append(
            SecGreenwaldLtmCandidate(
                cik=first.cik,
                taxonomy=first.taxonomy,
                tag=first.tag,
                unit=first.unit,
                period_start=first.period_start,
                period_end=last.period_end,
                value=sum(
                    (quarter.value for quarter in quarters), start=Decimal(0)
                ),
                accessions=accessions,
                status=(
                    "conflicting_candidates"
                    if any(
                        quarter.status == "conflicting_candidates"
                        for quarter in quarters
                    )
                    else "candidate"
                ),
                quarters=quarters,
            )
        )

    amounts_by_window: dict[
        tuple[str, str, str, str, date, date], set[Decimal]
    ] = {}
    for candidate in raw_candidates:
        key = (
            candidate.cik,
            candidate.taxonomy,
            candidate.tag,
            candidate.unit,
            candidate.period_start,
            candidate.period_end,
        )
        amounts_by_window.setdefault(key, set()).add(candidate.value)

    candidates: list[SecGreenwaldLtmCandidate] = []
    for candidate in raw_candidates:
        key = (
            candidate.cik,
            candidate.taxonomy,
            candidate.tag,
            candidate.unit,
            candidate.period_start,
            candidate.period_end,
        )
        conflict = (
            candidate.status == "conflicting_candidates"
            or len(amounts_by_window[key]) > 1
        )
        candidates.append(
            SecGreenwaldLtmCandidate(
                cik=candidate.cik,
                taxonomy=candidate.taxonomy,
                tag=candidate.tag,
                unit=candidate.unit,
                period_start=candidate.period_start,
                period_end=candidate.period_end,
                value=candidate.value,
                accessions=candidate.accessions,
                status=("conflicting_candidates" if conflict else "candidate"),
                quarters=candidate.quarters,
            )
        )

    candidates.sort(
        key=lambda item: (
            item.cik,
            item.taxonomy,
            item.tag,
            item.unit,
            item.period_end,
            item.period_start,
            item.value,
            item.accessions,
        )
    )
    if not any(item.fiscal_period == "Q1" for item in observations):
        warnings.append(
            "No eligible reported Q1 facts were supplied; rolling LTM "
            "coverage is incomplete and remains unknown."
        )
    if not candidates:
        warnings.append(
            "No rolling LTM candidate could be assembled from four contiguous "
            "quarters. This is not evidence that the issuer lacks LTM results."
        )
    if any(item.status == "conflicting_candidates" for item in candidates):
        warnings.append(
            "Different quarter source-version combinations produce conflicting "
            "LTM amounts. All combinations remain visible; no fact version "
            "or LTM value is selected."
        )
    if len(candidates) > 1:
        warnings.append(
            "Multiple rolling LTM windows or source-version combinations are "
            "available. They remain separate and are not ranked."
        )
    return SecGreenwaldLtmReview(
        quarter_observations=observation_tuple,
        candidates=tuple(candidates),
        warnings=tuple(dict.fromkeys(warnings)),
    )


__all__ = [
    "LtmCandidateStatus",
    "QuarterLabel",
    "QuarterObservationStatus",
    "SecGreenwaldLtmCandidate",
    "SecGreenwaldLtmReview",
    "SecGreenwaldQuarterObservation",
    "build_sec_greenwald_ltm_candidates",
]
