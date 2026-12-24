"""Capex versus depreciation diagnostics for Greenwald analyst review.

This module compares only exact, same-context SEC Company Facts observations.
It does not estimate maintenance capex or classify investment as maintenance
versus growth.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from typing import Literal

from quantmind.preprocess.sec_edgar import SecFact

_CAPEX_TAGS = frozenset({"PaymentsToAcquirePropertyPlantAndEquipment"})
_DEPRECIATION_TAGS = frozenset(
    {
        "DepreciationDepletionAndAmortization",
        "DepreciationDepletionAndAmortizationPropertyPlantAndEquipment",
        "DepreciationDepletionAndAmortizationPropertyPlantAndEquipmentAndIntangibleAssets",
    }
)


@dataclass(frozen=True, slots=True)
class SecCapexReinvestmentCandidate:
    """One same-context capex/depreciation comparison, retaining source facts."""

    cik: str
    unit: str
    period_start: date | None
    period_end: date
    accession_number: str
    filing_date: date | None
    capex_fact: SecFact
    depreciation_fact: SecFact
    absolute_capex: Decimal
    depreciation: Decimal
    capex_to_depreciation_ratio: Decimal | None
    status: Literal["candidate", "conflict"]


@dataclass(frozen=True, slots=True)
class SecCapexReinvestmentReview:
    """Comparable capex/depreciation pairs and explicit coverage limitations."""

    candidates: tuple[SecCapexReinvestmentCandidate, ...]
    warnings: tuple[str, ...]


def assess_sec_capex_reinvestment(
    facts: tuple[SecFact, ...],
) -> SecCapexReinvestmentReview:
    """Pair exact US-GAAP capex and D&A observations without inferring upkeep.

    Pairing requires exact issuer, unit, duration/instant period and accession.
    Multiple tags or different values are retained as conflicting candidates.
    Cash-flow capex signs are normalized with absolute value only for the
    diagnostic ratio. No annualization, unit conversion, amendment selection,
    maintenance/growth split, or valuation adjustment is performed.
    """
    grouped: dict[
        tuple[str, str, date | None, date, str], dict[str, list[SecFact]]
    ] = {}
    warnings: list[str] = []
    for fact in facts:
        if fact.taxonomy != "us-gaap":
            continue
        if fact.tag not in _CAPEX_TAGS | _DEPRECIATION_TAGS:
            continue
        if not fact.accession_number:
            warnings.append(
                f"{fact.tag} ending {fact.end.isoformat()} omitted from "
                "same-filing comparison because accession provenance is missing."
            )
            continue
        key = (
            fact.cik,
            fact.unit,
            fact.start,
            fact.end,
            fact.accession_number,
        )
        bucket = grouped.setdefault(key, {"capex": [], "depreciation": []})
        metric = "capex" if fact.tag in _CAPEX_TAGS else "depreciation"
        bucket[metric].append(fact)

    candidates: list[SecCapexReinvestmentCandidate] = []
    for key, bucket in grouped.items():
        capex_facts = bucket["capex"]
        depreciation_facts = bucket["depreciation"]
        if not capex_facts or not depreciation_facts:
            missing = "capex" if not capex_facts else "depreciation"
            warnings.append(
                f"{key[0]} {key[4]} {key[3].isoformat()}: no same-context "
                f"{missing} observation; no ratio calculated."
            )
            continue
        capex_values = {item.value for item in capex_facts}
        depreciation_values = {item.value for item in depreciation_facts}
        conflict = (
            len(capex_values) > 1
            or len(depreciation_values) > 1
            or len({item.tag for item in depreciation_facts}) > 1
        )
        for capex in capex_facts:
            for depreciation in depreciation_facts:
                ratio = (
                    abs(capex.value) / depreciation.value
                    if depreciation.value > 0
                    else None
                )
                candidates.append(
                    SecCapexReinvestmentCandidate(
                        cik=capex.cik,
                        unit=capex.unit,
                        period_start=capex.start,
                        period_end=capex.end,
                        accession_number=capex.accession_number or "",
                        filing_date=capex.filed,
                        capex_fact=capex,
                        depreciation_fact=depreciation,
                        absolute_capex=abs(capex.value),
                        depreciation=depreciation.value,
                        capex_to_depreciation_ratio=ratio,
                        status="conflict" if conflict else "candidate",
                    )
                )
                if ratio is None:
                    warnings.append(
                        f"{capex.cik} {capex.accession_number}: depreciation "
                        "is not positive; capex-to-depreciation ratio omitted."
                    )
        if conflict:
            warnings.append(
                f"{key[0]} {key[4]} {key[3].isoformat()}: differing same-context "
                "capex or depreciation values remain unresolved."
            )

    candidates.sort(
        key=lambda item: (
            item.cik,
            item.period_end,
            item.period_start or item.period_end,
            item.accession_number,
            item.capex_fact.tag,
            item.depreciation_fact.tag,
        )
    )
    if not candidates:
        warnings.append(
            "No same-context capex/depreciation comparison was possible. "
            "Missing observations are not zero and do not imply that the "
            "issuer had no capital investment or depreciation."
        )
    return SecCapexReinvestmentReview(
        candidates=tuple(candidates),
        warnings=tuple(dict.fromkeys(warnings)),
    )


__all__ = [
    "SecCapexReinvestmentCandidate",
    "SecCapexReinvestmentReview",
    "assess_sec_capex_reinvestment",
]
