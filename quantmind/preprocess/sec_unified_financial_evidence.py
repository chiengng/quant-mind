"""Unified, source-linked SEC financial evidence for Greenwald research."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from typing import Literal, TypeAlias

from quantmind.preprocess.sec_edgar import (
    SecFact,
    SecFinancials,
    SecInlineXbrlCollection,
    SecSource,
    SecXbrlInstanceCollection,
)
from quantmind.preprocess.sec_inline_xbrl import (
    InlineXbrlContext,
    InlineXbrlFact,
    InlineXbrlUnit,
)
from quantmind.preprocess.sec_research_inputs import (
    SecResearchInput,
    SecResearchInputIndex,
)
from quantmind.preprocess.sec_xbrl_instance import (
    XbrlInstanceContext,
    XbrlInstanceFact,
    XbrlInstanceUnit,
)

EvidenceSourceKind = Literal[
    "company_facts",
    "financial_statement_notes",
    "inline_xbrl",
    "native_xbrl",
]
SecFinancialSourceRecord: TypeAlias = (
    SecFact | SecResearchInput | InlineXbrlFact | XbrlInstanceFact
)
SecFinancialContext: TypeAlias = InlineXbrlContext | XbrlInstanceContext
SecFinancialUnit: TypeAlias = InlineXbrlUnit | XbrlInstanceUnit


@dataclass(frozen=True, slots=True)
class SecFinancialEvidence:
    """One observation in the unified index, linked to its typed source record."""

    evidence_id: str
    source_kind: EvidenceSourceKind
    issuer_cik: str
    issuer_name: str
    accession_number: str | None
    form: str | None
    filing_date: str | None
    report_date: str | None
    fiscal_year: int | None
    fiscal_period: str | None
    source_filename: str | None
    taxonomy: str | None
    concept: str
    concept_label: str | None
    raw_value: str
    unit: str | None
    period_start: str | None
    period_end: str | None
    period_instant: str | None
    context_ref: str | None
    unit_ref: str | None
    decimals: str | None
    precision: str | None
    dimension_segments: str | None
    dimensions: tuple[tuple[str, str, str], ...]
    source: SecSource | None
    source_record: SecFinancialSourceRecord
    context: SecFinancialContext | None = None
    unit_definition: SecFinancialUnit | None = None
    period_forever: bool | None = None
    dimension_identity: tuple[tuple[str, str], ...] | None = None


@dataclass(frozen=True, slots=True)
class SecUnifiedFinancialEvidenceIndex:
    """Issuer-wide evidence index over the selected SEC collection results."""

    issuer_cik: str
    issuer_name: str
    evidence: tuple[SecFinancialEvidence, ...]
    warnings: tuple[str, ...]

    @property
    def evidence_count(self) -> int:
        """Return the number of source observations without deduplication."""
        return len(self.evidence)

    @property
    def source_counts(self) -> tuple[tuple[EvidenceSourceKind, int], ...]:
        """Count records by source family in a stable order."""
        kinds: tuple[EvidenceSourceKind, ...] = (
            "company_facts",
            "financial_statement_notes",
            "inline_xbrl",
            "native_xbrl",
        )
        return tuple(
            (kind, sum(item.source_kind == kind for item in self.evidence))
            for kind in kinds
        )

    def by_accession(
        self, accession_number: str
    ) -> tuple[SecFinancialEvidence, ...]:
        """Return all evidence records for one exact SEC accession number."""
        return tuple(
            item
            for item in self.evidence
            if item.accession_number == accession_number
        )

    def by_source_kind(
        self, source_kind: EvidenceSourceKind
    ) -> tuple[SecFinancialEvidence, ...]:
        """Return all records from one source family without ranking them."""
        return tuple(
            item for item in self.evidence if item.source_kind == source_kind
        )


def _cik_key(value: str) -> str:
    """Normalize CIK padding only for issuer-identity comparison."""
    digits = value.strip()
    if not digits.isdigit():
        raise ValueError(f"issuer CIK must contain only digits: {value!r}")
    return str(int(digits))


def _iso(value: date | None) -> str | None:
    """Return a date as ISO text, preserving missing values."""
    return value.isoformat() if value is not None else None


def _make_id(
    kind: EvidenceSourceKind,
    accession: str | None,
    filename: str | None,
    ordinal: int,
) -> str:
    """Create a stable source-family/filing/record locator."""
    parts = (
        kind,
        accession or "no-accession",
        filename or "no-filename",
        f"{ordinal:06d}",
    )
    return ":".join(parts)


_XBRLI_NAMESPACE = "http://www.xbrl.org/2003/instance"
_ISO4217_NAMESPACE = "http://www.xbrl.org/2003/iso4217"


def _unit_measure_token(expanded: str | None) -> str | None:
    """Return a stable token only when the measure QName is namespace-resolved."""
    if not expanded or not expanded.startswith("{") or "}" not in expanded:
        return None
    namespace, local = expanded[1:].split("}", 1)
    if namespace == _ISO4217_NAMESPACE:
        return local
    if namespace == _XBRLI_NAMESPACE and local in {"pure", "shares"}:
        return local
    return expanded


def _unit_signature(unit: SecFinancialUnit | None) -> str | None:
    """Render a resolved XBRL unit without performing unit conversion.

    Standard ISO 4217 currencies and XBRL pure/shares measures use their
    Company Facts spellings. Other measures retain their exact expanded
    QName. Lexical prefixes alone are insufficient to establish comparability.
    """
    if unit is None:
        return None

    numerator = unit.numerator or unit.measures
    numerator_expanded = unit.numerator_expanded or unit.measures_expanded
    denominator = unit.denominator
    denominator_expanded = unit.denominator_expanded

    def tokens(
        lexical_values: tuple[str, ...],
        expanded_values: tuple[str | None, ...],
    ) -> tuple[str, ...] | None:
        if not lexical_values or len(expanded_values) != len(lexical_values):
            return None
        result = tuple(
            token
            for expanded in expanded_values
            if (token := _unit_measure_token(expanded))
        )
        return (
            tuple(sorted(result))
            if len(result) == len(lexical_values)
            else None
        )

    top = tokens(numerator, numerator_expanded)
    bottom = tokens(denominator, denominator_expanded)
    if not top or (denominator and not bottom):
        return None

    numerator_text = " * ".join(top)
    if denominator:
        if bottom is None:
            return None
        return f"{numerator_text} / {' * '.join(bottom)}"
    return numerator_text


def _dimensions_from_inline(
    context: InlineXbrlContext | None,
) -> tuple[tuple[str, str, str], ...]:
    if context is None:
        return ()
    return tuple(
        (item.axis, item.member, item.kind) for item in context.dimensions
    )


def _dimensions_from_instance(
    context: XbrlInstanceContext | None,
) -> tuple[tuple[str, str, str], ...]:
    if context is None:
        return ()
    return tuple(
        (item.axis, item.member, item.kind) for item in context.dimensions
    )


def _dimension_identity_from_inline(
    context: InlineXbrlContext | None,
) -> tuple[tuple[str, str], ...] | None:
    """Return expanded dimension QNames only when every axis/member resolves."""
    if context is None:
        return None
    if not context.dimensions:
        return ()
    identity: list[tuple[str, str]] = []
    for item in context.dimensions:
        if (
            item.kind != "explicit"
            or item.axis_expanded is None
            or item.member_expanded is None
        ):
            return None
        identity.append((item.axis_expanded, item.member_expanded))
    return tuple(identity)


def _dimension_identity_from_instance(
    context: XbrlInstanceContext | None,
) -> tuple[tuple[str, str], ...] | None:
    """Return expanded dimension QNames only when every axis/member resolves."""
    if context is None:
        return None
    if not context.dimensions:
        return ()
    identity: list[tuple[str, str]] = []
    for item in context.dimensions:
        if (
            item.kind != "explicit"
            or item.axis_expanded is None
            or item.member_expanded is None
        ):
            return None
        identity.append((item.axis_expanded, item.member_expanded))
    return tuple(identity)


def _issuer_identity(
    company_facts: SecFinancials | None,
    notes: SecResearchInputIndex | None,
    inline: SecInlineXbrlCollection | None,
    native: SecXbrlInstanceCollection | None,
) -> tuple[str, str]:
    candidates: list[tuple[str, str]] = []
    if company_facts is not None:
        candidates.append((company_facts.issuer.cik, company_facts.issuer.name))
    if notes is not None:
        candidates.append((notes.issuer_cik, notes.issuer_name))
    if inline is not None:
        candidates.append((inline.issuer.cik, inline.issuer.name))
    if native is not None:
        candidates.append((native.issuer.cik, native.issuer.name))
    if not candidates:
        raise ValueError("at least one SEC evidence source must be provided")

    cik, name = candidates[0]
    expected = _cik_key(cik)
    for candidate_cik, candidate_name in candidates[1:]:
        if _cik_key(candidate_cik) != expected:
            raise ValueError(
                "SEC evidence sources must refer to the same issuer CIK; "
                f"received {cik!r} ({name}) and "
                f"{candidate_cik!r} ({candidate_name})"
            )
    return cik.zfill(10), name


def _index_company_facts(
    collection: SecFinancials,
    evidence: list[SecFinancialEvidence],
    warnings: list[str],
) -> None:
    """Add Company Facts observations with their response provenance."""
    warnings.extend(collection.warnings)
    filings = {filing.accession_number: filing for filing in collection.filings}
    source = next(
        (
            item
            for item in collection.sources
            if "companyfacts" in item.url.casefold()
        ),
        None,
    )
    if source is None and collection.facts:
        warnings.append(
            "Company Facts records have no matching Company Facts response "
            "source in SecFinancials.sources; source provenance is unavailable."
        )

    for ordinal, fact in enumerate(sorted(collection.facts, key=repr), start=1):
        filing = filings.get(fact.accession_number or "")
        evidence.append(
            SecFinancialEvidence(
                evidence_id=_make_id(
                    "company_facts", fact.accession_number, None, ordinal
                ),
                source_kind="company_facts",
                issuer_cik=fact.cik.zfill(10),
                issuer_name=collection.issuer.name,
                accession_number=fact.accession_number,
                form=fact.form or (filing.form if filing else None),
                filing_date=_iso(fact.filed)
                or (_iso(filing.filing_date) if filing else None),
                report_date=_iso(filing.report_date) if filing else None,
                fiscal_year=fact.fiscal_year,
                fiscal_period=fact.fiscal_period,
                source_filename=None,
                taxonomy=fact.taxonomy,
                concept=fact.tag,
                concept_label=fact.label,
                raw_value=str(fact.value),
                unit=fact.unit,
                period_start=_iso(fact.start),
                period_end=_iso(fact.end),
                period_instant=_iso(fact.end) if fact.start is None else None,
                context_ref=None,
                unit_ref=None,
                decimals=None,
                precision=None,
                dimension_segments=None,
                dimensions=(),
                source=source,
                source_record=fact,
            )
        )


def _index_notes(
    collection: SecResearchInputIndex,
    evidence: list[SecFinancialEvidence],
    warnings: list[str],
) -> None:
    """Add joined Financial Statement and Notes observations."""
    warnings.extend(collection.warnings)
    for ordinal, fact in enumerate(sorted(collection.facts, key=repr), start=1):
        source = SecSource(
            url=fact.source_url,
            sha256=fact.source_sha256,
            retrieved_at=fact.source_retrieved_at,
        )
        evidence.append(
            SecFinancialEvidence(
                evidence_id=_make_id(
                    "financial_statement_notes",
                    fact.accession_number,
                    fact.table_name.upper(),
                    ordinal,
                ),
                source_kind="financial_statement_notes",
                issuer_cik=fact.issuer_cik.zfill(10),
                issuer_name=(fact.issuer_name or collection.issuer_name),
                accession_number=fact.accession_number or None,
                form=fact.form or None,
                filing_date=fact.filing_date or None,
                report_date=fact.report_period or None,
                fiscal_year=(
                    int(fact.fiscal_year)
                    if fact.fiscal_year.isdigit()
                    else None
                ),
                fiscal_period=fact.fiscal_period or None,
                source_filename=fact.table_name.upper(),
                taxonomy=fact.taxonomy_version or None,
                concept=fact.tag,
                concept_label=fact.concept_label or None,
                raw_value=fact.raw_value,
                unit=fact.unit or None,
                period_start=None,
                period_end=fact.period_end or None,
                period_instant=None,
                context_ref=None,
                unit_ref=None,
                decimals=None,
                precision=None,
                dimension_segments=fact.dimension_segments or None,
                dimensions=(),
                source=source,
                source_record=fact,
            )
        )


def _index_inline(
    collection: SecInlineXbrlCollection,
    evidence: list[SecFinancialEvidence],
    warnings: list[str],
) -> None:
    """Add Inline XBRL facts with their resolved context and unit objects."""
    warnings.extend(collection.warnings)
    for document in collection.documents:
        warnings.extend(
            f"{document.filing.accession_number}: {item}"
            for item in document.data.warnings
        )
        contexts = {item.id: item for item in document.data.contexts}
        units = {item.id: item for item in document.data.units}
        missing_context_refs: set[str] = set()
        missing_unit_refs: set[str] = set()
        for ordinal, fact in enumerate(
            sorted(document.data.facts, key=repr), start=1
        ):
            context = contexts.get(fact.context_ref or "")
            unit = units.get(fact.unit_ref or "")
            if fact.context_ref and context is None:
                missing_context_refs.add(fact.context_ref)
            if fact.unit_ref and _unit_signature(unit) is None:
                missing_unit_refs.add(fact.unit_ref)
            evidence.append(
                SecFinancialEvidence(
                    evidence_id=_make_id(
                        "inline_xbrl",
                        document.filing.accession_number,
                        document.filing.primary_document,
                        ordinal,
                    ),
                    source_kind="inline_xbrl",
                    issuer_cik=document.filing.cik.zfill(10),
                    issuer_name=collection.issuer.name,
                    accession_number=document.filing.accession_number,
                    form=document.filing.form,
                    filing_date=_iso(document.filing.filing_date),
                    report_date=_iso(document.filing.report_date),
                    fiscal_year=None,
                    fiscal_period=None,
                    source_filename=document.filing.primary_document,
                    taxonomy=None,
                    concept=fact.concept_qname or fact.name or "",
                    concept_label=None,
                    raw_value=fact.raw_value,
                    unit=_unit_signature(unit),
                    period_start=context.period_start if context else None,
                    period_end=context.period_end if context else None,
                    period_instant=(
                        context.period_instant if context else None
                    ),
                    context_ref=fact.context_ref,
                    unit_ref=fact.unit_ref,
                    decimals=fact.decimals,
                    precision=fact.precision,
                    dimension_segments=None,
                    dimensions=_dimensions_from_inline(context),
                    source=document.source,
                    source_record=fact,
                    context=context,
                    unit_definition=unit,
                    period_forever=(
                        context.period_forever if context else None
                    ),
                    dimension_identity=_dimension_identity_from_inline(context),
                )
            )
        if missing_context_refs:
            warnings.append(
                f"{document.filing.accession_number}: "
                f"{len(missing_context_refs)} fact context reference(s) "
                "could not be resolved; original references were retained "
                "and period/dimensional context is unknown."
            )

        if missing_unit_refs:
            warnings.append(
                f"{document.filing.accession_number}: "
                f"{len(missing_unit_refs)} fact unit reference(s) could not "
                "be resolved; original references were retained and unit "
                "comparability is unknown."
            )


def _index_native(
    collection: SecXbrlInstanceCollection,
    evidence: list[SecFinancialEvidence],
    warnings: list[str],
) -> None:
    """Add native XBRL facts with their resolved context and unit objects."""
    warnings.extend(collection.warnings)
    for document in collection.documents:
        warnings.extend(
            f"{document.filing.accession_number}/{document.filename}: {item}"
            for item in document.data.warnings
        )
        contexts = {item.id: item for item in document.data.contexts}
        units = {item.id: item for item in document.data.units}
        missing_context_refs: set[str] = set()
        missing_unit_refs: set[str] = set()
        for ordinal, fact in enumerate(
            sorted(document.data.facts, key=repr), start=1
        ):
            context = contexts.get(fact.context_ref or "")
            unit = units.get(fact.unit_ref or "")
            if fact.context_ref and context is None:
                missing_context_refs.add(fact.context_ref)
            if fact.unit_ref and _unit_signature(unit) is None:
                missing_unit_refs.add(fact.unit_ref)
            evidence.append(
                SecFinancialEvidence(
                    evidence_id=_make_id(
                        "native_xbrl",
                        document.filing.accession_number,
                        document.filename,
                        ordinal,
                    ),
                    source_kind="native_xbrl",
                    issuer_cik=document.filing.cik.zfill(10),
                    issuer_name=collection.issuer.name,
                    accession_number=document.filing.accession_number,
                    form=document.filing.form,
                    filing_date=_iso(document.filing.filing_date),
                    report_date=_iso(document.filing.report_date),
                    fiscal_year=None,
                    fiscal_period=None,
                    source_filename=document.filename,
                    taxonomy=None,
                    concept=fact.concept_qname,
                    concept_label=None,
                    raw_value=fact.raw_value,
                    unit=_unit_signature(unit),
                    period_start=context.period_start if context else None,
                    period_end=context.period_end if context else None,
                    period_instant=(
                        context.period_instant if context else None
                    ),
                    context_ref=fact.context_ref,
                    unit_ref=fact.unit_ref,
                    decimals=fact.decimals,
                    precision=fact.precision,
                    dimension_segments=None,
                    dimensions=_dimensions_from_instance(context),
                    source=document.source,
                    source_record=fact,
                    context=context,
                    unit_definition=unit,
                    period_forever=(
                        context.period_forever if context else None
                    ),
                    dimension_identity=_dimension_identity_from_instance(
                        context
                    ),
                )
            )
        if missing_context_refs:
            warnings.append(
                f"{document.filing.accession_number}/{document.filename}: "
                f"{len(missing_context_refs)} fact context reference(s) "
                "could not be resolved; original references were retained "
                "and period/dimensional context is unknown."
            )

        if missing_unit_refs:
            warnings.append(
                f"{document.filing.accession_number}/{document.filename}: "
                f"{len(missing_unit_refs)} fact unit reference(s) could not "
                "be resolved; original references were retained and unit "
                "comparability is unknown."
            )


def index_sec_financial_evidence(
    *,
    company_facts: SecFinancials | None = None,
    financial_statement_notes: SecResearchInputIndex | None = None,
    inline_xbrl: SecInlineXbrlCollection | None = None,
    native_xbrl: SecXbrlInstanceCollection | None = None,
) -> SecUnifiedFinancialEvidenceIndex:
    """Unify already-collected SEC observations into one provenance-rich index.

    This pure indexer performs no network requests, normalization,
    reconciliation, deduplication, period derivation or valuation calculations.
    Every input observation retains its original typed source record.
    """
    issuer_cik, issuer_name = _issuer_identity(
        company_facts, financial_statement_notes, inline_xbrl, native_xbrl
    )
    evidence: list[SecFinancialEvidence] = []
    warnings: list[str] = []

    if company_facts is not None:
        _index_company_facts(company_facts, evidence, warnings)
    if financial_statement_notes is not None:
        _index_notes(financial_statement_notes, evidence, warnings)
    if inline_xbrl is not None:
        _index_inline(inline_xbrl, evidence, warnings)
    if native_xbrl is not None:
        _index_native(native_xbrl, evidence, warnings)

    if not evidence:
        warnings.append(
            "The supplied SEC collections contained no financial fact "
            "observations."
        )
    return SecUnifiedFinancialEvidenceIndex(
        issuer_cik=issuer_cik,
        issuer_name=issuer_name,
        evidence=tuple(evidence),
        warnings=tuple(dict.fromkeys(warnings)),
    )


__all__ = [
    "EvidenceSourceKind",
    "SecFinancialEvidence",
    "SecUnifiedFinancialEvidenceIndex",
    "index_sec_financial_evidence",
]
