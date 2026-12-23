"""Source-linked capital-structure and risk evidence discovery.

This module produces inspectable research leads from existing structured SEC
financial evidence and narrative filing sections. It does not infer economic
risk, determine liability values, or calculate valuation adjustments.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import date
from typing import Literal, TypeAlias

from quantmind.preprocess.sec_filing_narratives import (
    SecFilingNarrativeIndex,
    SecFilingNarrativeSection,
)
from quantmind.preprocess.sec_unified_financial_evidence import (
    SecFinancialEvidence,
    SecUnifiedFinancialEvidenceIndex,
)

CapitalStructureRiskCategory = Literal[
    "debt_maturities",
    "leases",
    "pensions_and_postemployment",
    "preferred_and_convertible_claims",
    "equity_dilution",
    "guarantees_and_contingencies",
    "covenants_and_restrictions",
    "liquidity_and_credit",
    "audit_and_internal_controls",
]
CapitalStructureRiskSourceKind = Literal["financial_fact", "filing_narrative"]
CapitalStructureRiskSourceRecord: TypeAlias = (
    SecFinancialEvidence | SecFilingNarrativeSection
)

_CATEGORY_TERMS: tuple[
    tuple[CapitalStructureRiskCategory, tuple[str, ...]], ...
] = (
    (
        "debt_maturities",
        (
            "debt maturity",
            "debt maturities",
            "maturities of debt",
            "long term debt",
            "short term debt",
            "borrowings",
            "notes payable",
            "debt obligations",
            "principal payments",
            "scheduled maturities",
            "commercial paper",
            "revolving credit",
            "term loan",
            "secured debt",
            "unsecured debt",
            "interest bearing debt",
        ),
    ),
    (
        "leases",
        (
            "operating lease",
            "finance lease",
            "capital lease",
            "lease liability",
            "lease liabilities",
            "lease obligation",
            "lease obligations",
            "right of use asset",
            "lease payments",
            "lease commitments",
            "lease maturity",
        ),
    ),
    (
        "pensions_and_postemployment",
        (
            "pension",
            "defined benefit",
            "defined contribution",
            "postretirement",
            "post retirement",
            "post employment",
            "opeb",
            "projected benefit obligation",
            "accumulated benefit obligation",
            "funded status",
            "plan assets",
            "retiree medical",
            "healthcare benefits",
        ),
    ),
    (
        "preferred_and_convertible_claims",
        (
            "preferred stock",
            "preferred share",
            "preferred shares",
            "convertible debt",
            "convertible note",
            "convertible notes",
            "convertible security",
            "convertible securities",
            "mezzanine equity",
            "temporary equity",
            "redemption",
            "redeemable preferred",
        ),
    ),
    (
        "equity_dilution",
        (
            "diluted shares",
            "potentially dilutive",
            "share based compensation",
            "stock based compensation",
            "stock option",
            "restricted stock unit",
            "restricted stock units",
            "rsu",
            "warrant",
            "dilutive securities",
            "equity incentive plan",
            "outstanding awards",
            "anti dilutive",
            "treasury stock method",
            "dilution",
            "shares reserved",
            "unvested shares",
        ),
    ),
    (
        "guarantees_and_contingencies",
        (
            "guarantee",
            "guarantees",
            "contingent liability",
            "contingent liabilities",
            "contingency",
            "contingencies",
            "indemnification",
            "letters of credit",
            "standby letter",
            "surety bond",
            "purchase obligation",
            "purchase obligations",
            "loss contingency",
            "legal proceeding",
            "environmental remediation",
            "self insurance",
        ),
    ),
    (
        "covenants_and_restrictions",
        (
            "debt covenant",
            "debt covenants",
            "covenant",
            "financial covenant",
            "financial covenants",
            "restrictive covenant",
            "leverage ratio",
            "interest coverage",
            "borrowing base",
            "event of default",
            "cross default",
            "acceleration",
            "restricted payments",
            "security interest",
            "collateral",
            "covenant compliance",
        ),
    ),
    (
        "liquidity_and_credit",
        (
            "liquidity",
            "cash and cash equivalents",
            "available liquidity",
            "credit facility",
            "credit facilities",
            "committed credit",
            "revolver availability",
            "short term investments",
            "working capital",
            "liquidity resources",
            "liquidity needs",
            "going concern",
            "material uncertainty",
            "refinancing risk",
        ),
    ),
    (
        "audit_and_internal_controls",
        (
            "critical audit matter",
            "critical audit matters",
            "audit opinion",
            "auditor report",
            "independent registered public accounting firm",
            "internal control over financial reporting",
            "material weakness",
            "significant deficiency",
            "restatement",
            "going concern paragraph",
            "controls and procedures",
            "internal controls",
            "audit committee",
        ),
    ),
)

_CATEGORY_ORDER: tuple[CapitalStructureRiskCategory, ...] = tuple(
    category for category, _ in _CATEGORY_TERMS
)
_SPACE = re.compile(r"\s+")


@dataclass(frozen=True, slots=True)
class SecCapitalStructureRiskLead:
    """One category-specific lead linked to its original SEC evidence record."""

    lead_id: str
    category: CapitalStructureRiskCategory
    source_kind: CapitalStructureRiskSourceKind
    issuer_cik: str
    issuer_name: str
    accession_number: str
    form: str
    filing_date: str
    report_date: str | None
    concept_or_heading: str
    matched_terms: tuple[str, ...]
    source_filename: str
    section_id: str | None
    line_start: int | None
    line_end: int | None
    raw_value: str | None
    unit: str | None
    source_url: str | None
    source_sha256: str | None
    source_retrieved_at: str | None
    source_record: CapitalStructureRiskSourceRecord


@dataclass(frozen=True, slots=True)
class SecCapitalStructureRiskIndex:
    """Inspectably classified risk and capital-structure research leads."""

    issuer_cik: str
    issuer_name: str
    leads: tuple[SecCapitalStructureRiskLead, ...]
    warnings: tuple[str, ...]

    @property
    def lead_count(self) -> int:
        """Return the number of category-specific leads."""
        return len(self.leads)

    @property
    def category_counts(
        self,
    ) -> tuple[tuple[CapitalStructureRiskCategory, int], ...]:
        """Count leads per category in a stable, documented order."""
        return tuple(
            (category, sum(item.category == category for item in self.leads))
            for category in _CATEGORY_ORDER
        )

    def by_category(
        self, category: CapitalStructureRiskCategory
    ) -> tuple[SecCapitalStructureRiskLead, ...]:
        """Return every lead for one category without ranking it."""
        return tuple(item for item in self.leads if item.category == category)

    def by_accession(
        self, accession_number: str
    ) -> tuple[SecCapitalStructureRiskLead, ...]:
        """Return every lead tied to an exact SEC filing accession."""
        return tuple(
            item
            for item in self.leads
            if item.accession_number == accession_number
        )


def _normalize(value: str) -> str:
    """Fold text for conservative substring discovery."""
    return re.sub(r"[^a-z0-9]", "", _SPACE.sub(" ", value.casefold()))


def _cik_key(value: str) -> str:
    """Normalize CIK zero padding only for issuer identity comparison."""
    digits = value.strip()
    if not digits.isdigit():
        raise ValueError(f"issuer CIK must contain only digits: {value!r}")
    return str(int(digits))


def _iso(value: date | str | None) -> str | None:
    """Render date values as ISO strings without deriving new dates."""
    return value.isoformat() if isinstance(value, date) else value


def _classify(
    text: str,
) -> tuple[tuple[CapitalStructureRiskCategory, tuple[str, ...]], ...]:
    """Return all categories and matching terms; never select a single label."""
    normalized = _normalize(text)
    matches = []
    for category, terms in _CATEGORY_TERMS:
        hits = tuple(term for term in terms if _normalize(term) in normalized)
        if hits:
            matches.append((category, hits))
    return tuple(matches)


def _financial_search_text(item: SecFinancialEvidence) -> str:
    """Build a search view from concepts and dimensions, not the numeric value."""
    source_record = item.source_record
    description = getattr(source_record, "concept_description", None)
    dimension_text = " ".join(
        part for dimension in item.dimensions for part in dimension
    )
    return " ".join(
        value
        for value in (
            item.concept,
            item.concept_label or "",
            description or "",
            item.dimension_segments or "",
            dimension_text,
        )
        if value
    )


def _financial_leads(
    item: SecFinancialEvidence,
) -> tuple[SecCapitalStructureRiskLead, ...]:
    matches = _classify(_financial_search_text(item))
    source = item.source
    return tuple(
        SecCapitalStructureRiskLead(
            lead_id=f"financial_fact:{item.evidence_id}:{category}",
            category=category,
            source_kind="financial_fact",
            issuer_cik=item.issuer_cik,
            issuer_name=item.issuer_name,
            accession_number=item.accession_number or "",
            form=item.form or "",
            filing_date=item.filing_date or "",
            report_date=item.report_date,
            concept_or_heading=item.concept_label or item.concept,
            matched_terms=terms,
            source_filename=item.source_filename or "",
            section_id=None,
            line_start=None,
            line_end=None,
            raw_value=item.raw_value,
            unit=item.unit,
            source_url=source.url if source else None,
            source_sha256=source.sha256 if source else None,
            source_retrieved_at=source.retrieved_at if source else None,
            source_record=item,
        )
        for category, terms in matches
    )


def _narrative_leads(
    item: SecFilingNarrativeSection,
) -> tuple[SecCapitalStructureRiskLead, ...]:
    matches = _classify(" ".join((*item.heading_path, item.heading, item.text)))
    return tuple(
        SecCapitalStructureRiskLead(
            lead_id=(
                f"filing_narrative:{item.accession_number}:"
                f"{item.filename}:{item.section_id}:{category}"
            ),
            category=category,
            source_kind="filing_narrative",
            issuer_cik=item.issuer_cik,
            issuer_name=item.issuer_name,
            accession_number=item.accession_number,
            form=item.form,
            filing_date=_iso(item.filing_date) or "",
            report_date=_iso(item.report_date),
            concept_or_heading=item.heading,
            matched_terms=terms,
            source_filename=item.filename,
            section_id=item.section_id,
            line_start=item.line_start,
            line_end=item.line_end,
            raw_value=None,
            unit=None,
            source_url=item.source_url,
            source_sha256=item.source_sha256,
            source_retrieved_at=item.source_retrieved_at,
            source_record=item,
        )
        for category, terms in matches
    )


def index_sec_capital_structure_risk(
    *,
    financial_evidence: SecUnifiedFinancialEvidenceIndex | None = None,
    filing_narratives: SecFilingNarrativeIndex | None = None,
) -> SecCapitalStructureRiskIndex:
    """Build risk/capital-structure leads from existing issuer evidence.

    This pure discovery layer performs no network requests, calculations,
    numerical aggregation, liability recognition, materiality assessment,
    completeness inference, or risk conclusions. A source may match multiple
    categories; all matched terms and original source records are retained.
    """
    candidates: list[tuple[str, str]] = []
    if financial_evidence is not None:
        candidates.append(
            (financial_evidence.issuer_cik, financial_evidence.issuer_name)
        )
    if filing_narratives is not None:
        candidates.append(
            (filing_narratives.issuer_cik, filing_narratives.issuer_name)
        )
    if not candidates:
        raise ValueError("at least one SEC evidence index must be provided")

    issuer_cik, issuer_name = candidates[0]
    expected_cik = _cik_key(issuer_cik)
    for candidate_cik, candidate_name in candidates[1:]:
        if _cik_key(candidate_cik) != expected_cik:
            raise ValueError(
                "SEC evidence indexes must refer to the same issuer CIK; "
                f"received {issuer_cik!r} ({issuer_name}) and "
                f"{candidate_cik!r} ({candidate_name})"
            )

    leads: list[SecCapitalStructureRiskLead] = []
    warnings: list[str] = []
    if financial_evidence is not None:
        warnings.extend(financial_evidence.warnings)
        for item in financial_evidence.evidence:
            leads.extend(_financial_leads(item))
    if filing_narratives is not None:
        warnings.extend(filing_narratives.warnings)
        for item in filing_narratives.sections:
            leads.extend(_narrative_leads(item))

    if not leads:
        warnings.append(
            "No capital-structure or risk discovery terms matched the supplied "
            "SEC evidence. This does not establish that the issuer has no such "
            "obligations, exposures, or disclosures."
        )

    return SecCapitalStructureRiskIndex(
        issuer_cik=issuer_cik.zfill(10),
        issuer_name=issuer_name,
        leads=tuple(leads),
        warnings=tuple(dict.fromkeys(warnings)),
    )


__all__ = [
    "CapitalStructureRiskCategory",
    "CapitalStructureRiskSourceKind",
    "SecCapitalStructureRiskIndex",
    "SecCapitalStructureRiskLead",
    "index_sec_capital_structure_risk",
]
