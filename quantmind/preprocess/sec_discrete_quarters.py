"""Conservative SEC year-to-date to discrete-quarter candidates.

The module derives arithmetic candidates only from adjacent, explicitly
reported fiscal periods. It preserves both source facts and never selects an
authoritative filing version.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from typing import Literal

from quantmind.preprocess.sec_edgar import SecFact, classify_sec_fact_period

_PRIOR_PERIOD: dict[str, str] = {"Q2": "Q1", "Q3": "Q2", "FY": "Q3"}
_EXPECTED_KIND: dict[str, str] = {
    "Q1": "quarter_length",
    "Q2": "half_year_length",
    "Q3": "nine_month_length",
    "FY": "annual_length",
}
_EXPECTED_FORM: dict[str, frozenset[str]] = {
    "Q1": frozenset({"10-Q", "10-Q/A"}),
    "Q2": frozenset({"10-Q", "10-Q/A"}),
    "Q3": frozenset({"10-Q", "10-Q/A"}),
    "FY": frozenset({"10-K", "10-K/A"}),
}


@dataclass(frozen=True, slots=True)
class SecDiscreteQuarterCandidate:
    """One arithmetic quarter candidate with both original YTD source facts."""

    cik: str
    taxonomy: str
    tag: str
    unit: str
    fiscal_year: int
    fiscal_period: str
    period_start: date
    period_end: date
    prior_period_end: date
    current_ytd_value: Decimal
    prior_ytd_value: Decimal
    discrete_value: Decimal
    current_accession: str
    current_filed: date
    prior_accession: str
    prior_filed: date
    status: Literal["candidate", "conflicting_candidates"]
    current_fact: SecFact
    prior_fact: SecFact


@dataclass(frozen=True, slots=True)
class SecDiscreteQuarterReview:
    """All derivation candidates and limitations for a supplied fact collection."""

    candidates: tuple[SecDiscreteQuarterCandidate, ...]
    warnings: tuple[str, ...]


def derive_sec_discrete_quarter_candidates(
    facts: tuple[SecFact, ...],
) -> SecDiscreteQuarterReview:
    """Subtract adjacent YTD facts without silently choosing filing versions.

    Q2 is derived from six-month YTD less Q1 YTD; Q3 from nine-month YTD less
    six-month YTD; Q4 from annual FY less nine-month YTD. Pairing requires an
    exact issuer, taxonomy, tag, unit, fiscal year and period-start match,
    expected period-length bands, compatible filing forms, and increasing
    filing dates. Every eligible accession pairing is retained. If the
    resulting amounts differ across source-version pairings, each is marked
    conflicting_candidates. No amendment or duplicate is adjudicated.
    """
    eligible: dict[tuple[object, ...], list[SecFact]] = {}
    warnings: list[str] = []
    for fact in facts:
        period = fact.fiscal_period
        if period not in _EXPECTED_KIND:
            continue
        if fact.start is None or fact.fiscal_year is None:
            warnings.append(
                f"{fact.taxonomy}:{fact.tag} ending {fact.end.isoformat()} "
                "cannot participate in discrete-quarter derivation; exact "
                "duration start and fiscal year are required."
            )
            continue
        if (
            not fact.accession_number
            or fact.filed is None
            or fact.form not in _EXPECTED_FORM[period]
        ):
            warnings.append(
                f"{fact.taxonomy}:{fact.tag} {period} ending "
                f"{fact.end.isoformat()} lacks eligible filing provenance "
                "or an expected 10-Q/10-K form."
            )
            continue
        if classify_sec_fact_period(fact).kind != _EXPECTED_KIND[period]:
            continue
        key = (
            fact.cik,
            fact.taxonomy,
            fact.tag,
            fact.unit,
            fact.fiscal_year,
            fact.start,
            period,
        )
        eligible.setdefault(key, []).append(fact)

    raw: list[tuple[tuple[object, ...], SecFact, SecFact]] = []
    for key, current_facts in eligible.items():
        cik, taxonomy, tag, unit, fiscal_year, start, period = key
        prior_period = _PRIOR_PERIOD.get(str(period))
        if prior_period is None:
            continue
        prior_key = (
            cik,
            taxonomy,
            tag,
            unit,
            fiscal_year,
            start,
            prior_period,
        )
        prior_facts = eligible.get(prior_key, [])
        for current in current_facts:
            for prior in prior_facts:
                if (
                    current.end <= prior.end
                    or current.filed is None
                    or prior.filed is None
                    or current.filed <= prior.filed
                    or current.accession_number == prior.accession_number
                ):
                    continue
                raw.append((key, current, prior))

    amounts_by_period: dict[tuple[object, ...], set[Decimal]] = {}
    for key, current, prior in raw:
        period_key = (*key, current.end)
        amounts_by_period.setdefault(period_key, set()).add(
            current.value - prior.value
        )

    candidates: list[SecDiscreteQuarterCandidate] = []
    for key, current, prior in raw:
        cik, taxonomy, tag, unit, fiscal_year, start, period = key
        discrete_value = current.value - prior.value
        period_key = (*key, current.end)
        conflict = len(amounts_by_period[period_key]) > 1
        if current.start is None or current.fiscal_year is None:
            continue
        candidates.append(
            SecDiscreteQuarterCandidate(
                cik=str(cik),
                taxonomy=str(taxonomy),
                tag=str(tag),
                unit=str(unit),
                fiscal_year=current.fiscal_year,
                fiscal_period=str(period),
                period_start=current.start,
                period_end=current.end,
                prior_period_end=prior.end,
                current_ytd_value=current.value,
                prior_ytd_value=prior.value,
                discrete_value=discrete_value,
                current_accession=str(current.accession_number),
                current_filed=current.filed,  # type: ignore[arg-type]
                prior_accession=str(prior.accession_number),
                prior_filed=prior.filed,  # type: ignore[arg-type]
                status=("conflicting_candidates" if conflict else "candidate"),
                current_fact=current,
                prior_fact=prior,
            )
        )

    candidates.sort(
        key=lambda item: (
            item.cik,
            item.taxonomy,
            item.tag,
            item.unit,
            item.fiscal_year,
            item.fiscal_period,
            item.period_end,
            item.current_filed,
            item.current_accession,
            item.prior_filed,
            item.prior_accession,
        )
    )
    if not candidates:
        warnings.append(
            "No discrete-quarter candidate was derived from the supplied "
            "facts. This is not evidence that the issuer did not report "
            "quarterly results; inspect source coverage and fiscal-period "
            "metadata."
        )
    if any(item.status == "conflicting_candidates" for item in candidates):
        warnings.append(
            "Different eligible filing-version pairings produce different "
            "discrete-quarter amounts. All pairings remain visible; analyst "
            "review is required and no value is selected."
        )
    return SecDiscreteQuarterReview(
        candidates=tuple(candidates),
        warnings=tuple(dict.fromkeys(warnings)),
    )


__all__ = [
    "SecDiscreteQuarterCandidate",
    "SecDiscreteQuarterReview",
    "derive_sec_discrete_quarter_candidates",
]
