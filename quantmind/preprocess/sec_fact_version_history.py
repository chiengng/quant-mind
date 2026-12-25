"""Accession-aware SEC fact version history and restatement diagnostics.

This module compares observations across filing accessions without deciding
which version is authoritative. Same-accession disagreements remain separate
observations and are not mislabeled as restatements.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from decimal import Decimal

from quantmind.preprocess.sec_edgar import SecFact


@dataclass(frozen=True, slots=True)
class SecFactVersion:
    """One fact observation retained with its filing-version provenance."""

    cik: str
    taxonomy: str
    tag: str
    unit: str
    start: date | None
    end: date
    value: str
    accession_number: str
    form: str | None
    filed: date
    fiscal_year: int | None
    fiscal_period: str | None
    frame: str | None

    @property
    def is_amendment(self) -> bool:
        """Whether the source filing form is an SEC amendment form."""
        return bool(self.form and self.form.upper().endswith("/A"))


@dataclass(frozen=True, slots=True)
class SecFactRevisionCandidate:
    """Changed values for one exact concept, unit and reporting period."""

    cik: str
    taxonomy: str
    tag: str
    unit: str
    start: date | None
    end: date
    versions: tuple[SecFactVersion, ...]
    distinct_values: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class SecFactSameAccessionConflict:
    """Differing values repeated for one exact fact context in one accession."""

    cik: str
    taxonomy: str
    tag: str
    unit: str
    start: date | None
    end: date
    accession_number: str
    versions: tuple[SecFactVersion, ...]
    distinct_values: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class SecFactVersionHistory:
    """All eligible fact versions and detected cross-accession changes."""

    versions: tuple[SecFactVersion, ...]
    revision_candidates: tuple[SecFactRevisionCandidate, ...]
    same_accession_conflicts: tuple[SecFactSameAccessionConflict, ...]
    warnings: tuple[str, ...]


def index_sec_fact_version_history(
    facts: tuple[SecFact, ...],
) -> SecFactVersionHistory:
    """Preserve filing versions and flag changed values across accessions.

    Matching is deliberately strict: issuer, taxonomy, tag, unit, start and
    end must all match. Filing accession and filing date are required to
    establish version order. This does not resolve duplicate facts, choose a
    preferred accession, infer materiality, or decide whether a change is a
    formal restatement versus a comparative recast.
    """
    versions: list[SecFactVersion] = []
    warnings: list[str] = []
    grouped: dict[tuple[object, ...], list[SecFactVersion]] = {}
    grouped_by_accession: dict[tuple[object, ...], list[SecFactVersion]] = {}

    for fact in facts:
        accession = fact.accession_number
        filed = fact.filed
        if not accession or not filed:
            missing = []
            if not accession:
                missing.append("accession number")
            if not filed:
                missing.append("filing date")
            warnings.append(
                f"{fact.taxonomy}:{fact.tag} ending {fact.end.isoformat()} "
                f"omitted from version comparison; missing required "
                f"provenance: {', '.join(missing)}. Source fact remains in "
                "the caller's input."
            )
            continue
        version = SecFactVersion(
            cik=fact.cik,
            taxonomy=fact.taxonomy,
            tag=fact.tag,
            unit=fact.unit,
            start=fact.start,
            end=fact.end,
            value=str(fact.value),
            accession_number=accession,
            form=fact.form,
            filed=filed,
            fiscal_year=fact.fiscal_year,
            fiscal_period=fact.fiscal_period,
            frame=fact.frame,
        )
        versions.append(version)
        key = (
            fact.cik,
            fact.taxonomy,
            fact.tag,
            fact.unit,
            fact.start,
            fact.end,
        )
        grouped.setdefault(key, []).append(version)
        accession_key = (*key, accession)
        grouped_by_accession.setdefault(accession_key, []).append(version)

    same_accession_conflicts: list[SecFactSameAccessionConflict] = []
    for key, items in grouped_by_accession.items():
        distinct_values = tuple(sorted({item.value for item in items}))
        numeric_values = {Decimal(item.value) for item in items}
        if len(numeric_values) < 2:
            continue
        cik, taxonomy, tag, unit, start, end, accession = key
        ordered = tuple(
            sorted(items, key=lambda item: (item.filed, item.value))
        )
        same_accession_conflicts.append(
            SecFactSameAccessionConflict(
                cik=str(cik),
                taxonomy=str(taxonomy),
                tag=str(tag),
                unit=str(unit),
                start=start,  # type: ignore[arg-type]
                end=end,  # type: ignore[arg-type]
                accession_number=str(accession),
                versions=ordered,
                distinct_values=distinct_values,
            )
        )
    same_accession_conflicts.sort(
        key=lambda item: (
            item.cik,
            item.taxonomy,
            item.tag,
            item.unit,
            item.start or date.min,
            item.end,
            item.accession_number,
        )
    )

    revision_candidates: list[SecFactRevisionCandidate] = []
    for key, items in grouped.items():
        accessions = {item.accession_number for item in items}
        values = tuple(sorted({item.value for item in items}))
        numeric_values = {Decimal(item.value) for item in items}
        if len(accessions) < 2 or len(numeric_values) < 2:
            continue
        ordered = tuple(
            sorted(
                items,
                key=lambda item: (
                    item.filed,
                    item.accession_number,
                    item.value,
                ),
            )
        )
        cik, taxonomy, tag, unit, start, end = key
        revision_candidates.append(
            SecFactRevisionCandidate(
                cik=str(cik),
                taxonomy=str(taxonomy),
                tag=str(tag),
                unit=str(unit),
                start=start,  # type: ignore[arg-type]
                end=end,  # type: ignore[arg-type]
                versions=ordered,
                distinct_values=values,
            )
        )

    revision_candidates.sort(
        key=lambda item: (
            item.cik,
            item.taxonomy,
            item.tag,
            item.unit,
            item.start or date.min,
            item.end,
        )
    )
    versions.sort(
        key=lambda item: (
            item.cik,
            item.taxonomy,
            item.tag,
            item.unit,
            item.start or date.min,
            item.end,
            item.filed,
            item.accession_number,
        )
    )
    return SecFactVersionHistory(
        versions=tuple(versions),
        revision_candidates=tuple(revision_candidates),
        same_accession_conflicts=tuple(same_accession_conflicts),
        warnings=tuple(dict.fromkeys(warnings)),
    )


__all__ = [
    "SecFactRevisionCandidate",
    "SecFactSameAccessionConflict",
    "SecFactVersion",
    "SecFactVersionHistory",
    "index_sec_fact_version_history",
]
