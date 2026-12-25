"""Unified, source-traceable SEC evidence dossier for Greenwald research.

The dossier is a pure integration layer over already-collected SEC results.
It preserves typed source records and distinguishes issuer-linked disclosures
from third-party search candidates and CUSIP-scoped institutional holdings.
It does not reconcile facts, determine economic meaning, or calculate value.
"""

from __future__ import annotations

import hashlib
from collections import defaultdict
from dataclasses import dataclass
from datetime import date
from typing import Literal, TypeAlias

from quantmind.preprocess.sec_capital_structure_risk import (
    CapitalStructureRiskCategory,
    SecCapitalStructureRiskIndex,
    SecCapitalStructureRiskLead,
)
from quantmind.preprocess.sec_edgar import (
    SecFilingArchiveArtifact,
    SecIssuer,
    SecSource,
)
from quantmind.preprocess.sec_evidence_coverage import (
    SecEvidenceCoverageReport,
    SecEvidenceRefreshDiff,
    compare_sec_evidence_coverage,
)
from quantmind.preprocess.sec_filing_narratives import (
    NarrativeTopic,
    SecFilingNarrativeIndex,
    SecFilingNarrativeSection,
)
from quantmind.preprocess.sec_filing_tables import (
    SecFilingFootnoteEvidence,
    SecFilingTableEvidence,
    SecFilingTableIndex,
)
from quantmind.preprocess.sec_financial_statement_notes import SecDatasetRow
from quantmind.preprocess.sec_ownership_datasets import (
    SecForm13FCollection,
    SecInsiderTransactionsCollection,
)
from quantmind.preprocess.sec_ownership_search import (
    SecOwnershipCandidateDocument,
    SecOwnershipCandidateDocumentsCollection,
    SecOwnershipSearchCollection,
    SecOwnershipSearchHit,
)
from quantmind.preprocess.sec_unified_financial_evidence import (
    SecFinancialEvidence,
    SecUnifiedFinancialEvidenceIndex,
)

GreenwaldResearchTopic = Literal[
    "business_understanding",
    "industry_structure",
    "asset_value",
    "liabilities_and_claims",
    "earnings_power",
    "maintenance_and_reinvestment",
    "growth",
    "franchise_quality",
    "management_and_governance",
    "ownership",
    "financial_risk",
    "shareholder_claims_and_dilution",
    "other_sec_evidence",
]
_OTHER_TOPIC: tuple[GreenwaldResearchTopic, ...] = ("other_sec_evidence",)
GreenwaldEvidenceKind = Literal[
    "financial_fact",
    "filing_narrative",
    "filing_table",
    "filing_footnote",
    "capital_structure_risk_lead",
    "beneficial_ownership_search_candidate",
    "beneficial_ownership_filing_candidate",
    "beneficial_ownership_search_hit_document_candidate",
    "beneficial_ownership_filing_artifact_candidate",
    "insider_transaction_dataset_row",
    "institutional_holding_dataset_row",
]
GreenwaldAssociationStatus = Literal[
    "issuer_filing_source",
    "issuer_cik_filtered_dataset",
    "cross_filer_search_candidate",
    "cusip_filtered_candidate",
]
GreenwaldDossierSourceRecord: TypeAlias = (
    SecFinancialEvidence
    | SecFilingNarrativeSection
    | SecFilingTableEvidence
    | SecFilingFootnoteEvidence
    | SecCapitalStructureRiskLead
    | SecOwnershipSearchHit
    | SecOwnershipCandidateDocument
    | SecFilingArchiveArtifact
    | SecDatasetRow
)


@dataclass(frozen=True, slots=True)
class SecGreenwaldEvidenceRecord:
    """One dossier entry with its original typed source record and locators."""

    evidence_id: str
    evidence_kind: GreenwaldEvidenceKind
    source_family: str
    issuer_cik: str
    issuer_name: str
    association_status: GreenwaldAssociationStatus
    topics: tuple[GreenwaldResearchTopic, ...]
    accession_number: str | None
    form: str | None
    filing_date: str | None
    report_date: str | None
    filer_cik: str | None
    source_filename: str | None
    concept: str | None
    concept_label: str | None
    raw_value: str | None
    unit: str | None
    raw_text: str | None
    section_id: str | None
    table_id: str | None
    footnote_id: str | None
    line_start: int | None
    line_end: int | None
    period_start: str | None
    period_end: str | None
    period_instant: str | None
    dimensions: tuple[tuple[str, str, str], ...]
    matched_terms: tuple[str, ...]
    query: str | None
    source_url: str | None
    source_sha256: str | None
    source_retrieved_at: str | None
    filing_document_url: str | None
    source_record: GreenwaldDossierSourceRecord


@dataclass(frozen=True, slots=True)
class SecGreenwaldTopicCoverage:
    """Evidence counts and limitations for one Greenwald research topic."""

    topic: GreenwaldResearchTopic
    evidence_count: int
    candidate_count: int
    status: Literal[
        "evidence_available", "candidate_only", "no_indexed_evidence"
    ]
    interpretation: str


@dataclass(frozen=True, slots=True)
class SecGreenwaldComparisonCandidate:
    """Records sharing an exact concept/context, offered for manual comparison."""

    comparison_id: str
    concept: str
    period_start: str | None
    period_end: str | None
    period_instant: str | None
    unit: str
    dimensions: tuple[tuple[str, str, str], ...]
    evidence_ids: tuple[str, ...]
    source_families: tuple[str, ...]
    interpretation: str


@dataclass(frozen=True, slots=True)
class SecGreenwaldFilingRef:
    """One accession/form/filer locator in the dossier filing history."""

    accession_number: str
    form: str | None
    filing_date: str | None
    report_date: str | None
    filer_ciks: tuple[str, ...]
    association_statuses: tuple[GreenwaldAssociationStatus, ...]
    filing_document_urls: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class SecGreenwaldDossier:
    """Issuer-scoped Greenwald SEC dossier assembled from selected collections."""

    issuer_cik: str
    issuer_name: str
    records: tuple[SecGreenwaldEvidenceRecord, ...]
    topic_coverage: tuple[SecGreenwaldTopicCoverage, ...]
    filing_history: tuple[SecGreenwaldFilingRef, ...]
    comparison_candidates: tuple[SecGreenwaldComparisonCandidate, ...]
    coverage_report: SecEvidenceCoverageReport | None
    warnings: tuple[str, ...]
    coverage_refresh_diff: SecEvidenceRefreshDiff | None = None

    @property
    def evidence_count(self) -> int:
        """Return the number of preserved dossier records, without deduplication."""
        return len(self.records)

    def by_topic(
        self, topic: GreenwaldResearchTopic
    ) -> tuple[SecGreenwaldEvidenceRecord, ...]:
        """Return every record assigned to a discovery topic."""
        return tuple(item for item in self.records if topic in item.topics)

    def by_type(
        self, evidence_kind: GreenwaldEvidenceKind
    ) -> tuple[SecGreenwaldEvidenceRecord, ...]:
        """Return every record of one evidence kind."""
        return tuple(
            item for item in self.records if item.evidence_kind == evidence_kind
        )

    def by_accession(
        self, accession_number: str
    ) -> tuple[SecGreenwaldEvidenceRecord, ...]:
        """Return all evidence records for an exact accession number."""
        return tuple(
            item
            for item in self.records
            if item.accession_number == accession_number
        )

    def search(self, query: str) -> tuple[SecGreenwaldEvidenceRecord, ...]:
        """Search retained text, labels, concepts, filenames and matched terms."""
        needle = _normalize(query)
        if not needle:
            raise ValueError(
                "query must contain at least one searchable character"
            )
        return tuple(
            item
            for item in self.records
            if needle
            in _normalize(
                " ".join(
                    value
                    for value in (
                        item.concept or "",
                        item.concept_label or "",
                        item.raw_text or "",
                        item.source_filename or "",
                        " ".join(item.matched_terms),
                        item.query or "",
                    )
                    if value
                )
            )
        )


_TOPIC_ORDER: tuple[GreenwaldResearchTopic, ...] = (
    "business_understanding",
    "industry_structure",
    "asset_value",
    "liabilities_and_claims",
    "earnings_power",
    "maintenance_and_reinvestment",
    "growth",
    "franchise_quality",
    "management_and_governance",
    "ownership",
    "financial_risk",
    "shareholder_claims_and_dilution",
    "other_sec_evidence",
)

_TOPIC_LIMITATIONS: dict[GreenwaldResearchTopic, str] = {
    "business_understanding": (
        "Issuer descriptions are reported statements; corroborate products, "
        "customers, suppliers and distribution with external evidence."
    ),
    "industry_structure": (
        "Filings do not independently establish industry size, market share, "
        "capacity, competitor economics or industry structure."
    ),
    "asset_value": (
        "Disclosed book amounts are not replacement cost or liquidation value; "
        "asset condition and realizable proceeds require outside evidence."
    ),
    "liabilities_and_claims": (
        "Notes and filings describe reported obligations; legal completeness, "
        "priority, settlement and recovery may require additional research."
    ),
    "earnings_power": (
        "Historical reported results do not independently establish normalized "
        "or sustainable earnings power."
    ),
    "maintenance_and_reinvestment": (
        "Reported capital expenditure does not reliably separate maintenance "
        "from growth investment; operating evidence is also required."
    ),
    "growth": (
        "Historical growth and management plans are not proof of future growth "
        "or the returns available on reinvestment."
    ),
    "franchise_quality": (
        "Margins and narrative descriptions do not independently prove pricing "
        "power, retention, market share or a durable competitive advantage."
    ),
    "management_and_governance": (
        "Proxy and insider disclosures are partial evidence, not a standalone "
        "judgment of management quality or capital-allocation skill."
    ),
    "ownership": (
        "13D/G search hits are candidates until the filing's subject issuer and "
        "cover page are checked; 13F is manager-reported holdings, not a complete "
        "beneficial-ownership register."
    ),
    "financial_risk": (
        "Risk disclosures are not probability-weighted estimates of loss; "
        "undisclosed or uncollected exposures cannot be ruled out."
    ),
    "shareholder_claims_and_dilution": (
        "Disclosed share counts and instruments require instrument terms and "
        "period-specific review; this dossier does not calculate dilution."
    ),
    "other_sec_evidence": (
        "Unmapped evidence remains searchable; determine its relevance from the "
        "original filing and corroborating sources."
    ),
}

_NARRATIVE_TOPIC_MAP: dict[
    NarrativeTopic, tuple[GreenwaldResearchTopic, ...]
] = {
    "business_and_competition": (
        "business_understanding",
        "franchise_quality",
    ),
    "market_and_industry": ("industry_structure", "franchise_quality"),
    "operations_and_assets": (
        "asset_value",
        "maintenance_and_reinvestment",
    ),
    "segments_and_customers": (
        "business_understanding",
        "franchise_quality",
    ),
    "strategy_and_growth": ("growth",),
    "operating_performance": ("earnings_power",),
    "capital_allocation_and_reinvestment": (
        "maintenance_and_reinvestment",
        "growth",
    ),
    "debt_and_liquidity": ("liabilities_and_claims", "financial_risk"),
    "risk_and_contingencies": ("financial_risk", "liabilities_and_claims"),
    "legal_and_regulatory": ("financial_risk",),
    "management_and_governance": ("management_and_governance",),
    "executive_compensation": (
        "management_and_governance",
        "shareholder_claims_and_dilution",
    ),
    "ownership_and_related_parties": ("ownership", "management_and_governance"),
    "environment_and_safety": ("financial_risk", "asset_value"),
    "material_events_and_disclosures": ("other_sec_evidence",),
}

_RISK_TOPIC_MAP: dict[
    CapitalStructureRiskCategory, tuple[GreenwaldResearchTopic, ...]
] = {
    "debt_maturities": ("liabilities_and_claims", "financial_risk"),
    "leases": ("liabilities_and_claims", "financial_risk"),
    "pensions_and_postemployment": ("liabilities_and_claims", "financial_risk"),
    "preferred_and_convertible_claims": (
        "liabilities_and_claims",
        "shareholder_claims_and_dilution",
    ),
    "equity_dilution": ("shareholder_claims_and_dilution",),
    "guarantees_and_contingencies": (
        "liabilities_and_claims",
        "financial_risk",
    ),
    "covenants_and_restrictions": ("liabilities_and_claims", "financial_risk"),
    "liquidity_and_credit": ("financial_risk", "liabilities_and_claims"),
    "audit_and_internal_controls": ("financial_risk",),
}

_CANDIDATE_STATUSES = {
    "cross_filer_search_candidate",
    "cusip_filtered_candidate",
}

_TEXT_RULES: tuple[tuple[GreenwaldResearchTopic, tuple[str, ...]], ...] = (
    (
        "business_understanding",
        (
            "business",
            "product",
            "service",
            "customer",
            "supplier",
            "distribution",
        ),
    ),
    (
        "industry_structure",
        (
            "industry",
            "market share",
            "competitor",
            "competition",
            "cyclicality",
        ),
    ),
    (
        "asset_value",
        (
            "asset",
            "inventory",
            "receivable",
            "property plant",
            "goodwill",
            "intangible",
            "real estate",
        ),
    ),
    (
        "liabilities_and_claims",
        (
            "liability",
            "debt",
            "lease",
            "pension",
            "preferred",
            "convertible",
            "guarantee",
            "contingency",
            "payable",
            "obligation",
        ),
    ),
    (
        "earnings_power",
        (
            "revenue",
            "sales",
            "gross profit",
            "operating income",
            "net income",
            "earnings",
            "cash flow",
            "tax expense",
            "impairment",
            "restructuring",
        ),
    ),
    (
        "maintenance_and_reinvestment",
        (
            "capital expenditure",
            "capital expenditures",
            "depreciation",
            "amortization",
            "research and development",
            "r&d",
            "working capital",
            "acquisition",
        ),
    ),
    (
        "growth",
        ("growth", "expansion", "new product", "innovation", "acquisition"),
    ),
    (
        "franchise_quality",
        (
            "segment",
            "customer concentration",
            "pricing",
            "retention",
            "competitive advantage",
        ),
    ),
    (
        "management_and_governance",
        (
            "board",
            "director",
            "governance",
            "compensation",
            "related person",
            "related party",
            "executive officer",
        ),
    ),
    (
        "ownership",
        (
            "beneficial ownership",
            "voting power",
            "dispositive power",
            "principal shareholder",
            "reporting person",
            "insider",
            "13d",
            "13g",
            "13f",
        ),
    ),
    (
        "financial_risk",
        (
            "risk",
            "litigation",
            "regulatory",
            "going concern",
            "covenant",
            "concentration",
            "material weakness",
            "contingency",
        ),
    ),
    (
        "shareholder_claims_and_dilution",
        (
            "diluted",
            "dilution",
            "stock option",
            "restricted stock",
            "warrant",
            "repurchase",
            "share based",
            "equity award",
        ),
    ),
)


def _normalize(value: str) -> str:
    """Normalize text for deterministic keyword matching only."""
    return " ".join(
        "".join(
            char if char.isalnum() else " " for char in value.casefold()
        ).split()
    )


def _iso(value: date | str | None) -> str | None:
    """Return date-like source fields as ISO strings without deriving dates."""
    if isinstance(value, date):
        return value.isoformat()
    return value or None


def _cik_key(value: str) -> str:
    """Normalize CIK padding only for identity checks."""
    digits = value.strip()
    if not digits.isdigit():
        raise ValueError(f"issuer CIK must contain only digits: {value!r}")
    return str(int(digits))


def _filing_url_from_source(url: str | None) -> str | None:
    """Treat only a SEC Archives URL as a direct filing-artifact locator."""
    if url and "/archives/edgar/data/" in url.casefold():
        return url
    return None


def _infer_text_topics(text: str) -> tuple[GreenwaldResearchTopic, ...]:
    """Apply multi-label retrieval hints; do not infer economic conclusions."""
    normalized = _normalize(text)
    found: tuple[GreenwaldResearchTopic, ...] = tuple(
        topic
        for topic, terms in _TEXT_RULES
        if any(_normalize(term) in normalized for term in terms)
    )
    return found or _OTHER_TOPIC


def _financial_topics(
    item: SecFinancialEvidence,
) -> tuple[GreenwaldResearchTopic, ...]:
    """Map concept names, labels and dimensions to broad research questions."""
    dimensions = " ".join(part for dim in item.dimensions for part in dim)
    search_text = " ".join(
        value
        for value in (
            item.concept,
            item.concept_label or "",
            item.dimension_segments or "",
            dimensions,
        )
        if value
    )
    return _infer_text_topics(search_text)


def _source_values(
    source: SecSource | None,
) -> tuple[str | None, str | None, str | None]:
    if source is None:
        return None, None, None
    return source.url, source.sha256, source.retrieved_at


def _make_record(
    *,
    ordinal: int,
    evidence_kind: GreenwaldEvidenceKind,
    source_family: str,
    issuer: SecIssuer,
    association_status: GreenwaldAssociationStatus,
    topics: tuple[GreenwaldResearchTopic, ...],
    source_record: GreenwaldDossierSourceRecord,
    accession_number: str | None = None,
    form: str | None = None,
    filing_date: date | str | None = None,
    report_date: date | str | None = None,
    filer_cik: str | None = None,
    source_filename: str | None = None,
    concept: str | None = None,
    concept_label: str | None = None,
    raw_value: str | None = None,
    unit: str | None = None,
    raw_text: str | None = None,
    section_id: str | None = None,
    table_id: str | None = None,
    footnote_id: str | None = None,
    line_start: int | None = None,
    line_end: int | None = None,
    period_start: str | None = None,
    period_end: str | None = None,
    period_instant: str | None = None,
    dimensions: tuple[tuple[str, str, str], ...] = (),
    matched_terms: tuple[str, ...] = (),
    query: str | None = None,
    source_url: str | None = None,
    source_sha256: str | None = None,
    source_retrieved_at: str | None = None,
    filing_document_url: str | None = None,
) -> SecGreenwaldEvidenceRecord:
    identity = ":".join(
        (
            evidence_kind,
            accession_number or "no-accession",
            source_filename or "no-filename",
            f"{ordinal:08d}",
        )
    )
    return SecGreenwaldEvidenceRecord(
        evidence_id=identity,
        evidence_kind=evidence_kind,
        source_family=source_family,
        issuer_cik=issuer.cik.zfill(10),
        issuer_name=issuer.name,
        association_status=association_status,
        topics=tuple(dict.fromkeys(topics)),
        accession_number=accession_number,
        form=form,
        filing_date=_iso(filing_date),
        report_date=_iso(report_date),
        filer_cik=filer_cik.zfill(10)
        if filer_cik and filer_cik.isdigit()
        else filer_cik,
        source_filename=source_filename,
        concept=concept,
        concept_label=concept_label,
        raw_value=raw_value,
        unit=unit,
        raw_text=raw_text,
        section_id=section_id,
        table_id=table_id,
        footnote_id=footnote_id,
        line_start=line_start,
        line_end=line_end,
        period_start=period_start,
        period_end=period_end,
        period_instant=period_instant,
        dimensions=dimensions,
        matched_terms=matched_terms,
        query=query,
        source_url=source_url,
        source_sha256=source_sha256,
        source_retrieved_at=source_retrieved_at,
        filing_document_url=filing_document_url,
        source_record=source_record,
    )


def _financial_records(
    index: SecUnifiedFinancialEvidenceIndex, issuer: SecIssuer
) -> list[SecGreenwaldEvidenceRecord]:
    records = []
    for ordinal, item in enumerate(index.evidence, start=1):
        if _cik_key(item.issuer_cik) != _cik_key(issuer.cik):
            raise ValueError(
                "financial evidence records must refer to the same issuer CIK; "
                f"expected {issuer.cik!r} ({issuer.name}), received "
                f"{item.issuer_cik!r} ({item.issuer_name})"
            )
        source_url, source_hash, retrieved_at = _source_values(item.source)
        records.append(
            _make_record(
                ordinal=ordinal,
                evidence_kind="financial_fact",
                source_family=item.source_kind,
                issuer=issuer,
                association_status="issuer_filing_source",
                topics=_financial_topics(item),
                source_record=item,
                accession_number=item.accession_number,
                form=item.form,
                filing_date=item.filing_date,
                report_date=item.report_date,
                filer_cik=item.issuer_cik,
                source_filename=item.source_filename,
                concept=item.concept,
                concept_label=item.concept_label,
                raw_value=item.raw_value,
                unit=item.unit,
                period_start=item.period_start,
                period_end=item.period_end,
                period_instant=item.period_instant,
                dimensions=item.dimensions,
                source_url=source_url,
                source_sha256=source_hash,
                source_retrieved_at=retrieved_at,
                filing_document_url=_filing_url_from_source(source_url),
            )
        )
    return records


def _narrative_records(
    index: SecFilingNarrativeIndex, issuer: SecIssuer
) -> list[SecGreenwaldEvidenceRecord]:
    records = []
    for ordinal, item in enumerate(index.sections, start=1):
        _validate_issuer(issuer, [(item.issuer_cik, item.issuer_name)])
        topics: tuple[GreenwaldResearchTopic, ...] = tuple(
            mapped_topic
            for narrative_topic in item.topics
            for mapped_topic in _NARRATIVE_TOPIC_MAP.get(
                narrative_topic, _OTHER_TOPIC
            )
        )
        source_url = item.source_url
        records.append(
            _make_record(
                ordinal=ordinal,
                evidence_kind="filing_narrative",
                source_family="filing_narratives",
                issuer=issuer,
                association_status="issuer_filing_source",
                topics=topics or _OTHER_TOPIC,
                source_record=item,
                accession_number=item.accession_number,
                form=item.form,
                filing_date=item.filing_date,
                report_date=item.report_date,
                filer_cik=item.issuer_cik,
                source_filename=item.filename,
                concept=item.heading,
                raw_text=item.text,
                section_id=item.section_id,
                line_start=item.line_start,
                line_end=item.line_end,
                matched_terms=item.matched_terms,
                source_url=source_url,
                source_sha256=item.source_sha256,
                source_retrieved_at=item.source_retrieved_at,
                filing_document_url=_filing_url_from_source(source_url),
            )
        )
    return records


def _table_records(
    index: SecFilingTableIndex, issuer: SecIssuer
) -> list[SecGreenwaldEvidenceRecord]:
    records: list[SecGreenwaldEvidenceRecord] = []
    ordinal = 0
    for item in index.tables:
        _validate_issuer(issuer, [(item.issuer_cik, item.issuer_name)])
        ordinal += 1
        raw_text = "\n".join(
            " | ".join(cell.text for cell in row.cells) for row in item.rows
        )
        text = " ".join(
            value
            for value in (item.caption or "", item.summary or "", raw_text)
        )
        records.append(
            _make_record(
                ordinal=ordinal,
                evidence_kind="filing_table",
                source_family="filing_tables",
                issuer=issuer,
                association_status="issuer_filing_source",
                topics=_infer_text_topics(text),
                source_record=item,
                accession_number=item.accession_number,
                form=item.form,
                filing_date=item.filing_date,
                report_date=item.report_date,
                filer_cik=item.issuer_cik,
                source_filename=item.filename,
                concept=item.caption or item.summary or "Filing table",
                raw_text=raw_text,
                section_id=item.section_id,
                table_id=item.table_id,
                line_start=item.source_line_start or item.section_line_start,
                line_end=item.source_line_end or item.section_line_end,
                source_url=item.source_url,
                source_sha256=item.source_sha256,
                source_retrieved_at=item.source_retrieved_at,
                filing_document_url=_filing_url_from_source(item.source_url),
            )
        )
    for item in index.footnotes:
        _validate_issuer(issuer, [(item.issuer_cik, item.issuer_name)])
        ordinal += 1
        records.append(
            _make_record(
                ordinal=ordinal,
                evidence_kind="filing_footnote",
                source_family="filing_footnotes",
                issuer=issuer,
                association_status="issuer_filing_source",
                topics=_infer_text_topics(item.text),
                source_record=item,
                accession_number=item.accession_number,
                form=item.form,
                filing_date=item.filing_date,
                report_date=item.report_date,
                filer_cik=item.issuer_cik,
                source_filename=item.filename,
                concept="Filing footnote",
                raw_text=item.text,
                section_id=item.section_id,
                footnote_id=item.footnote_id,
                line_start=item.source_line_start or item.section_line_start,
                line_end=item.source_line_end or item.section_line_end,
                source_url=item.source_url,
                source_sha256=item.source_sha256,
                source_retrieved_at=item.source_retrieved_at,
                filing_document_url=_filing_url_from_source(item.source_url),
            )
        )
    return records


def _risk_records(
    index: SecCapitalStructureRiskIndex, issuer: SecIssuer
) -> list[SecGreenwaldEvidenceRecord]:
    records = []
    for ordinal, item in enumerate(index.leads, start=1):
        _validate_issuer(issuer, [(item.issuer_cik, item.issuer_name)])
        source_url = item.source_url
        topics = _RISK_TOPIC_MAP.get(item.category, ("financial_risk",))
        records.append(
            _make_record(
                ordinal=ordinal,
                evidence_kind="capital_structure_risk_lead",
                source_family=item.source_kind,
                issuer=issuer,
                association_status="issuer_filing_source",
                topics=topics,
                source_record=item,
                accession_number=item.accession_number or None,
                form=item.form or None,
                filing_date=item.filing_date or None,
                report_date=item.report_date,
                filer_cik=item.issuer_cik,
                source_filename=item.source_filename,
                concept=item.concept_or_heading,
                raw_value=item.raw_value,
                unit=item.unit,
                raw_text="; ".join(item.matched_terms),
                section_id=item.section_id,
                line_start=item.line_start,
                line_end=item.line_end,
                matched_terms=item.matched_terms,
                source_url=source_url,
                source_sha256=item.source_sha256,
                source_retrieved_at=item.source_retrieved_at,
                filing_document_url=_filing_url_from_source(source_url),
            )
        )
    return records


def _ownership_search_records(
    collection: SecOwnershipSearchCollection, issuer: SecIssuer
) -> list[SecGreenwaldEvidenceRecord]:
    records = []
    for ordinal, item in enumerate(collection.hits, start=1):
        records.append(
            _make_record(
                ordinal=ordinal,
                evidence_kind="beneficial_ownership_search_candidate",
                source_family="edgar_full_text_search",
                issuer=issuer,
                association_status="cross_filer_search_candidate",
                topics=("ownership",),
                source_record=item,
                accession_number=item.accession_number,
                form=item.form,
                filing_date=item.filing_date,
                report_date=item.report_date,
                filer_cik=item.filer_cik,
                source_filename=item.filename,
                concept="Schedule 13D/G candidate filing",
                raw_text="; ".join(item.display_names),
                query=item.query,
                source_url=item.source.url,
                source_sha256=item.source.sha256,
                source_retrieved_at=item.source.retrieved_at,
                filing_document_url=item.document_url,
            )
        )
    return records


def _ownership_document_records(
    collection: SecOwnershipCandidateDocumentsCollection,
    issuer: SecIssuer,
) -> list[SecGreenwaldEvidenceRecord]:
    """Index primary, matched and supporting files once per source identity."""
    records: list[SecGreenwaldEvidenceRecord] = []
    indexed_sources: set[tuple[str, str]] = set()
    seen_unfingerprinted_artifacts: set[tuple[str, str]] = set()
    ordinal = 0

    # Primary filing documents are unique at the accession level. Index all of
    # them before matched hits so an EFTS result for the primary stays primary.
    for item in collection.documents:
        hit = item.search_hit
        document = item.primary_document
        if document is None:
            continue
        identity = (document.source.url, document.source.sha256)
        if identity in indexed_sources:
            continue
        indexed_sources.add(identity)
        ordinal += 1
        records.append(
            _make_record(
                ordinal=ordinal,
                evidence_kind="beneficial_ownership_filing_candidate",
                source_family="cross_filer_ownership_filing_documents",
                issuer=issuer,
                association_status="cross_filer_search_candidate",
                topics=("ownership", "management_and_governance"),
                source_record=item,
                accession_number=hit.accession_number,
                form=hit.form,
                filing_date=hit.filing_date,
                report_date=hit.report_date,
                filer_cik=hit.filer_cik,
                source_filename=item.filing.primary_document,
                concept="Primary Schedule 13D/G candidate filing document",
                raw_text=document.content,
                matched_terms=hit.display_names,
                query=hit.query,
                source_url=document.source.url,
                source_sha256=document.source.sha256,
                source_retrieved_at=document.source.retrieved_at,
                filing_document_url=document.source.url,
            )
        )

    # Keep each distinct EFTS-matched file separate from the primary and from
    # other matched files in the same accession.
    for item in collection.documents:
        hit = item.search_hit
        document = item.matched_document
        if document is None:
            continue
        identity = (document.source.url, document.source.sha256)
        if identity in indexed_sources:
            continue
        indexed_sources.add(identity)
        ordinal += 1
        matched_topics: tuple[GreenwaldResearchTopic, ...] = _infer_text_topics(
            f"{hit.filename} {document.content}"
        )
        if "ownership" not in matched_topics:
            matched_topics = (*matched_topics, "ownership")
        records.append(
            _make_record(
                ordinal=ordinal,
                evidence_kind="beneficial_ownership_search_hit_document_candidate",
                source_family="cross_filer_ownership_search_hit_documents",
                issuer=issuer,
                association_status="cross_filer_search_candidate",
                topics=matched_topics,
                source_record=item,
                accession_number=hit.accession_number,
                form=hit.form,
                filing_date=hit.filing_date,
                report_date=hit.report_date,
                filer_cik=hit.filer_cik,
                source_filename=hit.filename,
                concept="EFTS-matched Schedule 13D/G document; may be an exhibit",
                raw_text=document.content,
                matched_terms=hit.display_names,
                query=hit.query,
                source_url=document.source.url,
                source_sha256=document.source.sha256,
                source_retrieved_at=document.source.retrieved_at,
                filing_document_url=document.source.url,
            )
        )

    # The archive is shared by all hits in an accession. Its remaining files
    # should therefore contribute one dossier artifact record apiece.
    for item in collection.documents:
        hit = item.search_hit
        archive = item.archive
        if archive is None:
            continue
        for artifact in archive.artifacts:
            source = artifact.source
            if source is not None:
                identity = (source.url, source.sha256)
                if identity in indexed_sources:
                    continue
                indexed_sources.add(identity)
            else:
                identity_without_source = (
                    hit.accession_number,
                    artifact.filename,
                )
                if identity_without_source in seen_unfingerprinted_artifacts:
                    continue
                seen_unfingerprinted_artifacts.add(identity_without_source)
            ordinal += 1
            artifact_topics: tuple[GreenwaldResearchTopic, ...] = (
                _infer_text_topics(f"{artifact.filename} {artifact.content}")
            )
            if "ownership" not in artifact_topics:
                artifact_topics = (*artifact_topics, "ownership")
            records.append(
                _make_record(
                    ordinal=ordinal,
                    evidence_kind="beneficial_ownership_filing_artifact_candidate",
                    source_family="cross_filer_ownership_filing_archive_artifacts",
                    issuer=issuer,
                    association_status="cross_filer_search_candidate",
                    topics=artifact_topics,
                    source_record=artifact,
                    accession_number=hit.accession_number,
                    form=hit.form,
                    filing_date=hit.filing_date,
                    report_date=hit.report_date,
                    filer_cik=hit.filer_cik,
                    source_filename=artifact.filename,
                    concept="Schedule 13D/G accession-folder artifact",
                    raw_text=artifact.content or "",
                    matched_terms=hit.display_names,
                    query=hit.query,
                    source_url=source.url if source is not None else None,
                    source_sha256=source.sha256 if source is not None else None,
                    source_retrieved_at=(
                        source.retrieved_at if source is not None else None
                    ),
                    filing_document_url=(
                        source.url if source is not None else hit.document_url
                    ),
                )
            )
    return records


def _row_value(row: SecDatasetRow, *names: str) -> str | None:
    for name in names:
        value = row.get(name)
        if value:
            return value
    return None


def _row_text(row: SecDatasetRow) -> str:
    return " | ".join(f"{key}={value}" for key, value in row.fields)


def _owner_cik(row: SecDatasetRow) -> str | None:
    for key, value in row.fields:
        lowered = key.casefold()
        if "owner" in lowered and "cik" in lowered and value.strip().isdigit():
            return value.strip().zfill(10)
    return None


def _insider_records(
    collection: SecInsiderTransactionsCollection, issuer: SecIssuer
) -> list[SecGreenwaldEvidenceRecord]:
    records = []
    ordinal = 0
    for dataset in collection.datasets:
        submissions = dataset.table("submission")
        submission_by_accession = (
            {
                value: row
                for row in submissions.rows
                if (value := row.get("accession_number"))
            }
            if submissions is not None
            else {}
        )
        for table in dataset.tables:
            for row in table.rows:
                ordinal += 1
                accession = _row_value(row, "accession_number")
                submission = submission_by_accession.get(accession or "")
                if submission is None:
                    submission = row
                form = _row_value(submission, "document_type", "form")
                filed = _row_value(submission, "filing_date", "filed")
                report = _row_value(
                    submission, "period_of_report", "period", "report_date"
                )
                raw_text = _row_text(row)
                topics = _infer_text_topics(f"{table.name} {raw_text}")
                if "ownership" not in topics:
                    topics = (*topics, "ownership")
                records.append(
                    _make_record(
                        ordinal=ordinal,
                        evidence_kind="insider_transaction_dataset_row",
                        source_family="insider_transactions",
                        issuer=issuer,
                        association_status="issuer_cik_filtered_dataset",
                        topics=topics,
                        source_record=row,
                        accession_number=accession,
                        form=form,
                        filing_date=filed,
                        report_date=report,
                        filer_cik=_owner_cik(row),
                        source_filename=table.name,
                        concept=table.name,
                        raw_text=raw_text,
                        query=None,
                        source_url=dataset.source.url,
                        source_sha256=dataset.source.sha256,
                        source_retrieved_at=dataset.source.retrieved_at,
                    )
                )
    return records


def _form13f_records(
    collection: SecForm13FCollection, issuer: SecIssuer
) -> list[SecGreenwaldEvidenceRecord]:
    records = []
    ordinal = 0
    for dataset in collection.datasets:
        submissions = dataset.table("submission")
        submission_by_accession = (
            {
                value: row
                for row in submissions.rows
                if (value := row.get("accession_number"))
            }
            if submissions is not None
            else {}
        )
        for table in dataset.tables:
            for row in table.rows:
                ordinal += 1
                accession = _row_value(row, "accession_number")
                submission = submission_by_accession.get(accession or "")
                if submission is None:
                    submission = row
                form = _row_value(submission, "submissiontype", "form")
                filed = _row_value(submission, "filing_date", "filed")
                report = _row_value(
                    submission, "period_of_report", "period", "report_date"
                )
                raw_text = _row_text(row)
                cusip = _row_value(row, "cusip")
                query = cusip or ", ".join(dataset.cusips)
                records.append(
                    _make_record(
                        ordinal=ordinal,
                        evidence_kind="institutional_holding_dataset_row",
                        source_family="form_13f",
                        issuer=issuer,
                        association_status="cusip_filtered_candidate",
                        topics=("ownership",),
                        source_record=row,
                        accession_number=accession,
                        form=form,
                        filing_date=filed,
                        report_date=report,
                        filer_cik=_row_value(submission, "cik", "manager_cik"),
                        source_filename=table.name,
                        concept=table.name,
                        raw_text=raw_text,
                        query=query,
                        source_url=dataset.source.url,
                        source_sha256=dataset.source.sha256,
                        source_retrieved_at=dataset.source.retrieved_at,
                    )
                )
    return records


def _validate_issuer(
    issuer: SecIssuer,
    candidates: list[tuple[str, str]],
) -> None:
    expected = _cik_key(issuer.cik)
    for candidate_cik, candidate_name in candidates:
        if _cik_key(candidate_cik) != expected:
            raise ValueError(
                "SEC dossier inputs must refer to the same issuer CIK; "
                f"expected {issuer.cik!r} ({issuer.name}), received "
                f"{candidate_cik!r} ({candidate_name})"
            )


def _topic_coverage(
    records: tuple[SecGreenwaldEvidenceRecord, ...],
) -> tuple[SecGreenwaldTopicCoverage, ...]:
    output = []
    for topic in _TOPIC_ORDER:
        related = tuple(item for item in records if topic in item.topics)
        candidate_count = sum(
            item.association_status in _CANDIDATE_STATUSES for item in related
        )
        evidence_count = len(related) - candidate_count
        if evidence_count:
            status = "evidence_available"
            interpretation = (
                f"{evidence_count} issuer-linked or issuer-filtered SEC evidence "
                f"record(s) are indexed. {_TOPIC_LIMITATIONS[topic]}"
            )
        elif candidate_count:
            status = "candidate_only"
            interpretation = (
                f"{candidate_count} candidate(s); "
                f"issuer/security link unverified. {_TOPIC_LIMITATIONS[topic]}"
            )
        else:
            status = "no_indexed_evidence"
            interpretation = (
                "No record for this topic was supplied to the dossier. This is "
                "a gap in the selected collections, not proof that the SEC has "
                f"no relevant disclosure. {_TOPIC_LIMITATIONS[topic]}"
            )
        output.append(
            SecGreenwaldTopicCoverage(
                topic=topic,
                evidence_count=evidence_count,
                candidate_count=candidate_count,
                status=status,
                interpretation=interpretation,
            )
        )
    return tuple(output)


def _filing_history(
    records: tuple[SecGreenwaldEvidenceRecord, ...],
) -> tuple[SecGreenwaldFilingRef, ...]:
    grouped: dict[
        tuple[str, str | None, str | None],
        list[SecGreenwaldEvidenceRecord],
    ] = defaultdict(list)
    for item in records:
        if item.accession_number:
            grouped[(item.accession_number, item.form, item.filer_cik)].append(
                item
            )
    output = []
    for (accession, form, filer_cik), items in grouped.items():
        urls = tuple(
            dict.fromkeys(
                item.filing_document_url
                for item in items
                if item.filing_document_url
            )
        )
        filers = (filer_cik,) if filer_cik else ()
        output.append(
            SecGreenwaldFilingRef(
                accession_number=accession,
                form=form,
                filing_date=next(
                    (item.filing_date for item in items if item.filing_date),
                    None,
                ),
                report_date=next(
                    (item.report_date for item in items if item.report_date),
                    None,
                ),
                filer_ciks=filers,
                association_statuses=tuple(
                    dict.fromkeys(item.association_status for item in items)
                ),
                filing_document_urls=urls,
            )
        )
    return tuple(
        sorted(
            output,
            key=lambda item: (
                item.filing_date or "",
                item.accession_number,
                item.form or "",
                item.filer_ciks,
            ),
        )
    )


def _comparison_candidates(
    records: tuple[SecGreenwaldEvidenceRecord, ...],
) -> tuple[SecGreenwaldComparisonCandidate, ...]:
    grouped: dict[
        tuple[
            str,
            str | None,
            str | None,
            str | None,
            str,
            tuple[tuple[str, str, str], ...],
        ],
        list[SecGreenwaldEvidenceRecord],
    ] = defaultdict(list)
    for item in records:
        if (
            item.evidence_kind != "financial_fact"
            or not item.concept
            or not item.unit
            or item.raw_value is None
            or not any(
                (item.period_start, item.period_end, item.period_instant)
            )
        ):
            continue
        key = (
            item.concept,
            item.period_start,
            item.period_end,
            item.period_instant,
            item.unit,
            item.dimensions,
        )
        grouped[key].append(item)

    output = []
    for key, items in grouped.items():
        source_families = tuple(sorted({item.source_family for item in items}))
        if len(items) < 2 or len(source_families) < 2:
            continue
        concept, start, end, instant, unit, dimensions = key
        digest = hashlib.sha256(repr(key).encode("utf-8")).hexdigest()[:16]
        output.append(
            SecGreenwaldComparisonCandidate(
                comparison_id=f"comparison:{digest}",
                concept=concept,
                period_start=start,
                period_end=end,
                period_instant=instant,
                unit=unit,
                dimensions=dimensions,
                evidence_ids=tuple(item.evidence_id for item in items),
                source_families=source_families,
                interpretation=(
                    "These observations share an exact concept, period, unit and "
                    "dimension key. Values and source records are retained as-is; "
                    "this is a comparison set, not a conflict finding or a choice "
                    "of the economically correct value."
                ),
            )
        )
    return tuple(sorted(output, key=lambda item: item.comparison_id))


def index_sec_greenwald_dossier(
    *,
    issuer: SecIssuer,
    financial_evidence: SecUnifiedFinancialEvidenceIndex | None = None,
    filing_narratives: SecFilingNarrativeIndex | None = None,
    filing_tables: SecFilingTableIndex | None = None,
    capital_structure_risk: SecCapitalStructureRiskIndex | None = None,
    ownership_search: SecOwnershipSearchCollection | None = None,
    ownership_documents: SecOwnershipCandidateDocumentsCollection | None = None,
    insider_transactions: SecInsiderTransactionsCollection | None = None,
    form13f: SecForm13FCollection | None = None,
    coverage_report: SecEvidenceCoverageReport | None = None,
    previous_coverage_report: SecEvidenceCoverageReport | None = None,
) -> SecGreenwaldDossier:
    """Assemble selected issuer SEC sources into one navigable evidence dossier.

    The issuer identity is explicit because cross-filer 13D/G search hits and
    CUSIP-filtered 13F rows do not independently prove the subject issuer.
    Issuer-scoped inputs are checked against that CIK. All source observations
    remain separate; no normalization, winner selection, amendment collapsing,
    valuation calculation or conflict resolution is performed.
    """
    inputs = (
        financial_evidence,
        filing_narratives,
        filing_tables,
        capital_structure_risk,
        ownership_search,
        ownership_documents,
        insider_transactions,
        form13f,
        coverage_report,
        previous_coverage_report,
    )
    if all(item is None for item in inputs):
        raise ValueError("at least one SEC evidence input must be provided")
    if not issuer.cik.strip().isdigit():
        raise ValueError("issuer CIK must contain only digits")
    if not issuer.name.strip():
        raise ValueError("issuer name must not be blank")

    issuer_candidates: list[tuple[str, str]] = []
    if financial_evidence is not None:
        issuer_candidates.append(
            (financial_evidence.issuer_cik, financial_evidence.issuer_name)
        )
    if filing_narratives is not None:
        issuer_candidates.append(
            (filing_narratives.issuer_cik, filing_narratives.issuer_name)
        )
    if filing_tables is not None:
        issuer_candidates.append(
            (filing_tables.issuer_cik, filing_tables.issuer_name)
        )
    if capital_structure_risk is not None:
        issuer_candidates.append(
            (
                capital_structure_risk.issuer_cik,
                capital_structure_risk.issuer_name,
            )
        )
    if ownership_documents is not None:
        issuer_candidates.append(
            (ownership_documents.issuer.cik, ownership_documents.issuer.name)
        )
    if insider_transactions is not None:
        issuer_candidates.append(
            (insider_transactions.issuer.cik, insider_transactions.issuer.name)
        )
    if coverage_report is not None:
        issuer_candidates.append(
            (coverage_report.issuer_cik, coverage_report.issuer_name)
        )
    if previous_coverage_report is not None:
        issuer_candidates.append(
            (
                previous_coverage_report.issuer_cik,
                previous_coverage_report.issuer_name,
            )
        )
    _validate_issuer(issuer, issuer_candidates)

    records: list[SecGreenwaldEvidenceRecord] = []
    warnings: list[str] = []
    if financial_evidence is not None:
        warnings.extend(financial_evidence.warnings)
        records.extend(_financial_records(financial_evidence, issuer))
    if filing_narratives is not None:
        warnings.extend(filing_narratives.warnings)
        records.extend(_narrative_records(filing_narratives, issuer))
    if filing_tables is not None:
        warnings.extend(filing_tables.warnings)
        records.extend(_table_records(filing_tables, issuer))
    if capital_structure_risk is not None:
        warnings.extend(capital_structure_risk.warnings)
        records.extend(_risk_records(capital_structure_risk, issuer))
    if ownership_search is not None:
        warnings.extend(ownership_search.warnings)
        records.extend(_ownership_search_records(ownership_search, issuer))
        warnings.append(
            "Schedule 13D/G hits are cross-filer search candidates scoped to the "
            "caller's issuer request; verify the subject issuer, security class, "
            "CUSIP and reporting-person disclosures in each original filing."
        )
        if not ownership_search.hits:
            warnings.append(
                "No 13D/G candidates were returned by the supplied search. "
                "Search scope, index coverage and paper filings limit what a "
                "zero-result search establishes."
            )
    if ownership_documents is not None:
        warnings.extend(ownership_documents.warnings)
        records.extend(_ownership_document_records(ownership_documents, issuer))
        if ownership_documents.documents:
            warnings.append(
                "Downloaded Schedule 13D/G documents remain cross-filer candidates. "
                "Review each filing's subject issuer, security class, CUSIP and "
                "reporting-person disclosures before associating it with the issuer."
            )
    if insider_transactions is not None:
        warnings.extend(insider_transactions.warnings)
        for dataset in insider_transactions.datasets:
            warnings.extend(dataset.warnings)
        records.extend(_insider_records(insider_transactions, issuer))
    if form13f is not None:
        warnings.extend(form13f.warnings)
        for dataset in form13f.datasets:
            warnings.extend(dataset.warnings)
        records.extend(_form13f_records(form13f, issuer))
        warnings.append(
            "Form 13F rows are filtered by caller-supplied CUSIP values. They "
            "are manager-reported position evidence, not verified beneficial "
            "ownership or proof that the CUSIPs map to the issuer."
        )
        if not any(
            item.evidence_kind == "institutional_holding_dataset_row"
            for item in records
        ):
            warnings.append(
                "No matching 13F rows were supplied; this does not establish "
                "that institutional holdings are absent."
            )
    if coverage_report is not None:
        warnings.extend(coverage_report.warnings)
    coverage_refresh_diff = None
    if previous_coverage_report is not None and coverage_report is not None:
        coverage_refresh_diff = compare_sec_evidence_coverage(
            previous_coverage_report, coverage_report
        )
        warnings.extend(coverage_refresh_diff.warnings)
    elif previous_coverage_report is not None:
        warnings.append(
            "A previous SEC coverage snapshot was supplied without a current "
            "snapshot; refresh changes are unknown and were not inferred."
        )

    record_tuple = tuple(records)
    if not record_tuple:
        warnings.append(
            "The supplied collections produced no individual dossier records. "
            "Review upstream coverage reports and acquisition warnings; this "
            "does not establish that SEC evidence is absent."
        )
    return SecGreenwaldDossier(
        issuer_cik=issuer.cik.zfill(10),
        issuer_name=issuer.name,
        records=record_tuple,
        topic_coverage=_topic_coverage(record_tuple),
        filing_history=_filing_history(record_tuple),
        comparison_candidates=_comparison_candidates(record_tuple),
        coverage_report=coverage_report,
        coverage_refresh_diff=coverage_refresh_diff,
        warnings=tuple(dict.fromkeys(warnings)),
    )


__all__ = [
    "GreenwaldAssociationStatus",
    "GreenwaldEvidenceKind",
    "GreenwaldResearchTopic",
    "SecGreenwaldComparisonCandidate",
    "SecGreenwaldDossier",
    "SecGreenwaldEvidenceRecord",
    "SecGreenwaldFilingRef",
    "SecGreenwaldTopicCoverage",
    "index_sec_greenwald_dossier",
]
