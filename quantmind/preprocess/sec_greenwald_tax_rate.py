"""Accession- and period-matched reported tax-rate review diagnostics.

Observed tax ratios are evidence for analyst review, not normalized tax rates.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from typing import Literal

from quantmind.preprocess.sec_greenwald_metric_candidates import (
    SecGreenwaldMetricCandidateReview,
)

TaxRateObservationStatus = Literal[
    "computed",
    "tax_benefit",
    "non_positive_pretax",
]
TaxRateContextStatus = Literal[
    "single_candidate",
    "conflict",
    "consistent_candidates",
    "non_positive_pretax",
    "no_comparable_pair",
]


@dataclass(frozen=True, slots=True)
class SecGreenwaldTaxRateObservation:
    """One exact-context pairing of reported tax and pretax candidates."""

    cik: str
    accession_number: str
    period_start: date
    period_end: date
    unit: str
    tax_expense_candidate_index: int
    pretax_income_candidate_index: int
    tax_expense: Decimal
    pretax_income: Decimal
    observed_tax_rate: Decimal | None
    status: TaxRateObservationStatus
    tax_mapping_status: str
    pretax_mapping_status: str


@dataclass(frozen=True, slots=True)
class SecGreenwaldTaxRateContext:
    """All candidate pairings for one exact filing and reporting period."""

    cik: str
    accession_number: str
    period_start: date
    period_end: date
    unit: str
    observations: tuple[SecGreenwaldTaxRateObservation, ...]
    status: TaxRateContextStatus


@dataclass(frozen=True, slots=True)
class SecGreenwaldTaxRateReview:
    """Reported tax-rate candidate pairs with explicit evidence limitations."""

    contexts: tuple[SecGreenwaldTaxRateContext, ...]
    warnings: tuple[str, ...]
    unmatched_tax_candidate_indices: tuple[int, ...]
    unmatched_pretax_candidate_indices: tuple[int, ...]


def build_sec_greenwald_tax_rate_review(
    metric_candidates: SecGreenwaldMetricCandidateReview | None,
) -> SecGreenwaldTaxRateReview:
    """Pair tax and pretax facts only on exact issuer, filing, unit and period."""
    if metric_candidates is None:
        return SecGreenwaldTaxRateReview(
            contexts=(),
            warnings=(
                "No metric candidate review was supplied; reported tax-rate "
                "coverage is unknown, not zero.",
            ),
            unmatched_tax_candidate_indices=(),
            unmatched_pretax_candidate_indices=(),
        )

    tax_by_context: dict[tuple[str, str, date, date, str], list[int]] = {}
    pretax_by_context: dict[tuple[str, str, date, date, str], list[int]] = {}
    tax_unmatched: list[int] = []
    pretax_unmatched: list[int] = []
    warnings = list(metric_candidates.warnings)

    for index, candidate in enumerate(metric_candidates.candidates):
        if candidate.metric not in {"income_tax_expense", "pretax_income"}:
            continue
        fact = candidate.fact
        if fact.start is None or not fact.accession_number:
            if candidate.metric == "income_tax_expense":
                tax_unmatched.append(index)
            else:
                pretax_unmatched.append(index)
            warnings.append(
                f"{candidate.metric} candidate {index} lacks a duration start "
                "or accession; it cannot be paired into a filing-specific "
                "reported tax-rate diagnostic."
            )
            continue
        key = (
            fact.cik,
            fact.accession_number,
            fact.start,
            fact.end,
            fact.unit,
        )
        target = (
            tax_by_context
            if candidate.metric == "income_tax_expense"
            else pretax_by_context
        )
        target.setdefault(key, []).append(index)

    all_contexts = sorted(
        set(tax_by_context) | set(pretax_by_context),
        key=lambda item: (item[0], item[1], item[2], item[3], item[4]),
    )
    contexts: list[SecGreenwaldTaxRateContext] = []
    for key in all_contexts:
        cik, accession, start, end, unit = key
        tax_indices = tax_by_context.get(key, [])
        pretax_indices = pretax_by_context.get(key, [])
        if not tax_indices or not pretax_indices:
            if tax_indices:
                tax_unmatched.extend(tax_indices)
            if pretax_indices:
                pretax_unmatched.extend(pretax_indices)
            warnings.append(
                f"Accession {accession} period {start} to {end} unit {unit} "
                "has no exact-context counterpart; no tax rate was calculated."
            )
            continue

        observations: list[SecGreenwaldTaxRateObservation] = []
        for tax_index in tax_indices:
            tax_candidate = metric_candidates.candidates[tax_index]
            for pretax_index in pretax_indices:
                pretax_candidate = metric_candidates.candidates[pretax_index]
                tax_value = tax_candidate.fact.value
                pretax_value = pretax_candidate.fact.value
                if pretax_value <= 0:
                    observed_rate = None
                    status: TaxRateObservationStatus = "non_positive_pretax"
                else:
                    observed_rate = tax_value / pretax_value
                    status = "tax_benefit" if tax_value < 0 else "computed"
                observations.append(
                    SecGreenwaldTaxRateObservation(
                        cik=cik,
                        accession_number=accession,
                        period_start=start,
                        period_end=end,
                        unit=unit,
                        tax_expense_candidate_index=tax_index,
                        pretax_income_candidate_index=pretax_index,
                        tax_expense=tax_value,
                        pretax_income=pretax_value,
                        observed_tax_rate=observed_rate,
                        status=status,
                        tax_mapping_status=tax_candidate.status,
                        pretax_mapping_status=pretax_candidate.status,
                    )
                )

        computed_rates = {
            item.observed_tax_rate
            for item in observations
            if item.observed_tax_rate is not None
        }
        if any(
            item.tax_mapping_status != "mapped"
            or item.pretax_mapping_status != "mapped"
            for item in observations
        ):
            warnings.append(
                f"Accession {accession} period {start} to {end} includes "
                "provisional taxonomy candidates; reported rates require "
                "concept review."
            )
        if len(computed_rates) > 1:
            context_status: TaxRateContextStatus = "conflict"
        elif any(
            item.status == "non_positive_pretax" for item in observations
        ):
            context_status = "non_positive_pretax"
            warnings.append(
                f"Accession {accession} period {start} to {end} includes "
                "non-positive pretax income; affected ratios were omitted."
            )
        elif len(observations) > 1:
            context_status = "consistent_candidates"
        else:
            context_status = "single_candidate"
        if context_status == "conflict":
            warnings.append(
                f"Accession {accession} period {start} to {end} has "
                "competing observed tax-rate results; none was selected."
            )
        contexts.append(
            SecGreenwaldTaxRateContext(
                cik=cik,
                accession_number=accession,
                period_start=start,
                period_end=end,
                unit=unit,
                observations=tuple(observations),
                status=context_status,
            )
        )

    if not contexts and not warnings:
        warnings.append(
            "No exact filing-scoped tax and pretax candidate pair was "
            "observed; coverage is unknown, not zero."
        )
    return SecGreenwaldTaxRateReview(
        contexts=tuple(contexts),
        warnings=tuple(dict.fromkeys(warnings)),
        unmatched_tax_candidate_indices=tuple(sorted(set(tax_unmatched))),
        unmatched_pretax_candidate_indices=tuple(sorted(set(pretax_unmatched))),
    )


__all__ = [
    "SecGreenwaldTaxRateContext",
    "SecGreenwaldTaxRateObservation",
    "SecGreenwaldTaxRateReview",
    "TaxRateContextStatus",
    "TaxRateObservationStatus",
    "build_sec_greenwald_tax_rate_review",
]
