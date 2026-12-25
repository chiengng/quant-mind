"""Convert verified unified SEC metric candidates into comparison observations."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal, InvalidOperation

from quantmind.knowledge.greenwald_evidence_comparison import (
    GreenwaldEvidenceObservation,
)
from quantmind.preprocess.sec_greenwald_metric_candidates_unified import (
    SecUnifiedGreenwaldMetricCandidateReview,
)


@dataclass(frozen=True, slots=True)
class GreenwaldEvidenceAdapterExclusion:
    """A source observation withheld from comparison with an explicit reason."""

    evidence_id: str
    reason: str


@dataclass(frozen=True, slots=True)
class GreenwaldEvidenceAdapterResult:
    """Verified comparison observations plus all withheld source records."""

    observations: tuple[GreenwaldEvidenceObservation, ...]
    exclusions: tuple[GreenwaldEvidenceAdapterExclusion, ...]
    warnings: tuple[str, ...]


_SOURCE_FAMILIES = {
    "company_facts": "sec_companyfacts",
    "financial_statement_notes": "sec_financial_statement_notes",
    "inline_xbrl": "sec_inline_xbrl",
    "native_xbrl": "sec_native_xbrl",
}


def _parse_date(value: str | None) -> date | None:
    if value is None:
        return None
    try:
        return date.fromisoformat(value)
    except ValueError:
        return None


def _exclusion(
    evidence_id: str, reason: str
) -> GreenwaldEvidenceAdapterExclusion:
    return GreenwaldEvidenceAdapterExclusion(
        evidence_id=evidence_id, reason=reason
    )


def adapt_sec_metric_candidates_for_greenwald_comparison(
    review: SecUnifiedGreenwaldMetricCandidateReview,
) -> GreenwaldEvidenceAdapterResult:
    """Adapt only validated, numeric, fully contextualized metric candidates.

    No unit conversion, value scaling, period derivation, or taxonomy inference
    is performed. Candidates that are provisional or context-incomplete remain
    visible in exclusions with a reason.
    """
    observations: list[GreenwaldEvidenceObservation] = []
    exclusions: list[GreenwaldEvidenceAdapterExclusion] = []
    warnings = list(review.warnings)

    for candidate in review.candidates:
        evidence = candidate.evidence
        if candidate.status != "mapped" or candidate.mapping is None:
            exclusions.append(
                _exclusion(
                    evidence.evidence_id,
                    f"Metric mapping is not validated (status={candidate.status}).",
                )
            )
            continue
        mapping = candidate.mapping
        if candidate.metric is None:
            exclusions.append(
                _exclusion(
                    evidence.evidence_id,
                    "No explicit canonical metric is assigned.",
                )
            )
            continue
        metric = candidate.metric
        if evidence.unit is None or not evidence.unit.strip():
            exclusions.append(
                _exclusion(
                    evidence.evidence_id,
                    "Resolved unit is unavailable; unit comparability is unknown.",
                )
            )
            continue
        unit = evidence.unit
        if evidence.context_ref is not None and evidence.context is None:
            exclusions.append(
                _exclusion(
                    evidence.evidence_id,
                    "Referenced XBRL context is unresolved.",
                )
            )
            continue
        if evidence.dimensions and evidence.dimension_identity is None:
            exclusions.append(
                _exclusion(
                    evidence.evidence_id,
                    "Dimensional identity is unresolved; comparison is unsafe.",
                )
            )
            continue
        if evidence.dimension_segments and not evidence.dimensions:
            exclusions.append(
                _exclusion(
                    evidence.evidence_id,
                    "Source dimensional segments are present but not parsed.",
                )
            )
            continue
        if evidence.period_forever is True:
            exclusions.append(
                _exclusion(
                    evidence.evidence_id,
                    "Forever context does not match an explicit instant/duration metric mapping.",
                )
            )
            continue

        source_record = evidence.source_record
        if evidence.source_kind in {"inline_xbrl", "native_xbrl"}:
            # These parsers expose a Decimal only after applying/validating
            # Inline transformations, scale and sign, or native fraction logic.
            source_value = getattr(source_record, "decimal_value", None)
            if source_value is None:
                exclusions.append(
                    _exclusion(
                        evidence.evidence_id,
                        "XBRL numeric value has no validated Decimal transformation; raw lexical text is not coerced.",
                    )
                )
                continue
        elif evidence.source_kind == "company_facts":
            source_value = getattr(source_record, "value", None)
        else:
            source_value = evidence.raw_value
        try:
            value = Decimal(str(source_value).strip())
        except (InvalidOperation, AttributeError, TypeError):
            exclusions.append(
                _exclusion(
                    evidence.evidence_id,
                    "Source value is not a plain Decimal; no numeric transformation was attempted.",
                )
            )
            continue
        if not value.is_finite():
            exclusions.append(
                _exclusion(evidence.evidence_id, "Raw value is not finite.")
            )
            continue

        if evidence.period_instant is not None or (
            mapping.period_type == "instant"
            and evidence.period_start is None
            and evidence.period_end is not None
        ):
            instant = _parse_date(
                evidence.period_instant or evidence.period_end
            )
            if instant is None:
                exclusions.append(
                    _exclusion(
                        evidence.evidence_id,
                        "Instant period date is missing or invalid.",
                    )
                )
                continue
            period_kind = "instant"
            period_start = instant
            period_end = instant
        else:
            period_start = _parse_date(evidence.period_start)
            period_end = _parse_date(evidence.period_end)
            if period_start is None or period_end is None:
                exclusions.append(
                    _exclusion(
                        evidence.evidence_id,
                        "Resolved duration boundaries are unavailable or invalid.",
                    )
                )
                continue
            period_kind = "duration"

        filed_at = None
        if evidence.filing_date:
            try:
                filed_at = datetime.fromisoformat(evidence.filing_date)
            except ValueError:
                # SEC filing dates commonly arrive as YYYY-MM-DD. Invalid
                # optional filing metadata is omitted, never guessed.
                filed_at = None

        observations.append(
            GreenwaldEvidenceObservation(
                evidence_id=evidence.evidence_id,
                metric_name=metric,
                value=value,
                unit=unit,
                period_kind=period_kind,
                period_start=period_start,
                period_end=period_end,
                source_family=_SOURCE_FAMILIES[evidence.source_kind],
                accession=evidence.accession_number,
                filed_at=filed_at,
                dimensions=evidence.dimensions,
                dimension_identity=evidence.dimension_identity,
            )
        )

    if exclusions:
        warnings.append(
            f"{len(exclusions)} SEC observations were withheld from comparison "
            "because mapping, numeric value, unit, period or dimensional context "
            "was not sufficiently resolved."
        )
    return GreenwaldEvidenceAdapterResult(
        observations=tuple(observations),
        exclusions=tuple(exclusions),
        warnings=tuple(dict.fromkeys(warnings)),
    )


__all__ = [
    "GreenwaldEvidenceAdapterExclusion",
    "GreenwaldEvidenceAdapterResult",
    "adapt_sec_metric_candidates_for_greenwald_comparison",
]
