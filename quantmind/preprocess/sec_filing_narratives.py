"""Section-level indexing of SEC filing narrative evidence.

This module organizes already-extracted SEC primary documents and archive
artifacts into source-linked sections. It does not summarize, interpret, or
calculate financial meaning.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, replace
from datetime import date
from typing import Literal

from quantmind.preprocess.sec_edgar import (
    SecFiling,
    SecFilingArchiveCollection,
    SecFilingDocuments,
    SecSource,
)

NarrativeTopic = Literal[
    "business_and_competition",
    "market_and_industry",
    "operations_and_assets",
    "segments_and_customers",
    "strategy_and_growth",
    "operating_performance",
    "capital_allocation_and_reinvestment",
    "debt_and_liquidity",
    "risk_and_contingencies",
    "legal_and_regulatory",
    "management_and_governance",
    "executive_compensation",
    "ownership_and_related_parties",
    "environment_and_safety",
    "material_events_and_disclosures",
]

_TOPIC_TERMS: tuple[tuple[NarrativeTopic, tuple[str, ...]], ...] = (
    (
        "business_and_competition",
        (
            "business model",
            "competitive advantage",
            "competitive position",
            "competition",
            "competitor",
            "product",
            "service",
            "distribution",
            "pricing",
            "brand",
            "supplier",
            "sales channel",
        ),
    ),
    (
        "market_and_industry",
        (
            "industry",
            "market share",
            "market size",
            "market condition",
            "addressable market",
            "industry trend",
            "economic condition",
            "cyclic",
            "regulatory environment",
        ),
    ),
    (
        "operations_and_assets",
        (
            "property plant and equipment",
            "capital asset",
            "manufacturing",
            "production facility",
            "production capacity",
            "inventory",
            "inventories",
            "real estate",
            "goodwill",
            "intangible asset",
            "impairment",
            "research and development",
            "research development",
            "supply chain",
            "capacity utilization",
        ),
    ),
    (
        "segments_and_customers",
        (
            "operating segment",
            "reportable segment",
            "geographic segment",
            "major customer",
            "significant customer",
            "customer concentration",
            "customer retention",
            "backlog",
            "remaining performance obligation",
            "contract liability",
            "contract asset",
        ),
    ),
    (
        "strategy_and_growth",
        (
            "growth strategy",
            "strategic initiative",
            "organic growth",
            "acquisition strategy",
            "expansion",
            "new product",
            "new market",
            "innovation",
            "research and development",
            "research development",
            "capital allocation strategy",
        ),
    ),
    (
        "operating_performance",
        (
            "management discussion and analysis",
            "operating results",
            "results of operations",
            "revenue",
            "net sales",
            "gross margin",
            "operating margin",
            "operating income",
            "cost of revenue",
            "restructuring",
            "impairment charge",
            "one time",
            "non recurring",
        ),
    ),
    (
        "capital_allocation_and_reinvestment",
        (
            "capital expenditure",
            "capital expenditures",
            "capital spending",
            "capital investment",
            "maintenance",
            "research and development",
            "research development",
            "acquisition",
            "business combination",
            "dividend",
            "share repurchase",
            "stock repurchase",
            "common stock repurchased",
            "capital allocation",
        ),
    ),
    (
        "debt_and_liquidity",
        (
            "liquidity",
            "capital resources",
            "debt maturity",
            "maturities of debt",
            "credit facility",
            "credit agreement",
            "covenant",
            "leverage",
            "interest rate",
            "borrowings",
            "indebtedness",
            "cash flow",
            "working capital",
        ),
    ),
    (
        "risk_and_contingencies",
        (
            "risk factor",
            "risk management",
            "contingency",
            "contingencies",
            "commitment",
            "guarantee",
            "concentration risk",
            "cybersecurity",
            "data security",
            "insurance",
            "pension obligation",
            "off balance sheet",
            "critical accounting estimate",
        ),
    ),
    (
        "legal_and_regulatory",
        (
            "legal proceeding",
            "litigation",
            "lawsuit",
            "regulatory proceeding",
            "regulatory compliance",
            "government regulation",
            "antitrust",
            "intellectual property dispute",
            "patent infringement",
            "settlement",
        ),
    ),
    (
        "management_and_governance",
        (
            "corporate governance",
            "board of directors",
            "board leadership",
            "director independence",
            "executive officer",
            "management team",
            "succession planning",
            "related person transaction",
            "related party transaction",
            "internal control",
            "audit committee",
        ),
    ),
    (
        "executive_compensation",
        (
            "executive compensation",
            "compensation discussion and analysis",
            "compensation committee",
            "incentive compensation",
            "equity incentive",
            "stock option",
            "performance share",
            "annual bonus",
            "say on pay",
            "director compensation",
        ),
    ),
    (
        "ownership_and_related_parties",
        (
            "beneficial ownership",
            "security ownership",
            "principal stockholder",
            "principal shareholder",
            "related party",
            "related person",
            "insider ownership",
            "major shareholder",
            "voting power",
            "change in control",
        ),
    ),
    (
        "environment_and_safety",
        (
            "environmental",
            "climate change",
            "greenhouse gas",
            "emissions",
            "sustainability",
            "occupational safety",
            "workplace safety",
            "product safety",
            "environmental remediation",
        ),
    ),
    (
        "material_events_and_disclosures",
        (
            "material event",
            "public announcement",
            "regulation fd",
            "entry into a material definitive agreement",
            "departure of director",
            "departure of officer",
            "appointment of director",
            "appointment of officer",
            "merger agreement",
            "acquisition agreement",
            "disposition",
            "divestiture",
            "bankruptcy",
            "reorganization",
            "change in control",
            "shareholder vote",
        ),
    ),
)

_MARKDOWN_HEADING = re.compile(r"^(?P<marks>#{1,6})\s+(?P<title>.+?)\s*#*\s*$")
_SEC_ITEM_HEADING = re.compile(
    r"^ITEM\s+(?P<number>\d+[A-Z]?(?:\.\d{2})?)\b\s*[.):-]?\s*(?P<title>.*?)\s*$",
    re.IGNORECASE,
)
_SEC_PART_HEADING = re.compile(r"^PART\s+(?P<part>[IVX]+)\b\s*(?P<title>.*?)\s*$", re.IGNORECASE)
_SPACE = re.compile(r"\s+")

_PROXY_HEADING_TERMS = (
    "business overview",
    "corporate governance",
    "executive compensation",
    "compensation discussion and analysis",
    "director compensation",
    "security ownership",
    "beneficial ownership",
    "related person transactions",
    "related party transactions",
    "principal stockholders",
    "principal shareholders",
    "board of directors",
    "board leadership",
    "audit committee",
    "nomination and governance",
    "risk oversight",
    "shareholder proposals",
    "proposal",
    "voting matters",
    "management team",
    "our directors",
    "our executive officers",
)

_EXTRACTED_STATUSES = {
    "html_extracted",
    "pdf_extracted",
    "text_extracted",
    "office_document_extracted",
    "spreadsheet_extracted",
}


@dataclass(frozen=True, slots=True)
class SecFilingNarrativeSection:
    """One filing section with its extracted-text locator and source provenance."""

    accession_number: str
    issuer_cik: str
    issuer_name: str
    form: str
    filing_date: date
    report_date: date | None
    primary_document: str
    filename: str
    is_primary: bool
    content_type: str
    extraction_status: str
    section_order: int
    section_id: str
    heading: str
    heading_kind: Literal["markdown", "sec_item", "sec_part", "keyword", "document"]
    heading_level: int
    heading_path: tuple[str, ...]
    line_start: int
    line_end: int
    text: str
    topics: tuple[NarrativeTopic, ...]
    matched_terms: tuple[str, ...]
    source_url: str
    source_sha256: str


@dataclass(frozen=True, slots=True)
class SecFilingNarrativeIndex:
    """Searchable narrative sections for one issuer and a bounded filing set."""

    issuer_cik: str
    issuer_name: str
    source_document_count: int
    sections: tuple[SecFilingNarrativeSection, ...]
    warnings: tuple[str, ...]

    @property
    def topic_counts(self) -> tuple[tuple[NarrativeTopic, int], ...]:
        """Count sections carrying each discovery topic."""
        return tuple(
            (topic, sum(topic in section.topics for section in self.sections))
            for topic, _ in _TOPIC_TERMS
        )

    @property
    def unclassified_section_count(self) -> int:
        """Count sections for which no discovery keyword matched."""
        return sum(not section.topics for section in self.sections)


@dataclass(frozen=True, slots=True)
class _NarrativeDocument:
    filing: SecFiling
    filename: str
    content: str
    content_type: str
    extraction_status: str
    is_primary: bool
    source: SecSource


@dataclass(frozen=True, slots=True)
class _Heading:
    line_index: int
    level: int
    title: str
    kind: Literal["markdown", "sec_item", "sec_part", "keyword"]


def _normalize_search_text(value: str) -> str:
    """Fold text for keyword discovery while retaining original source text."""
    return re.sub(r"[^a-z0-9]", "", value.casefold())


def _classify_section(
    heading: str, text: str
) -> tuple[tuple[NarrativeTopic, ...], tuple[str, ...]]:
    """Return broad discovery topics and their matched source terms.

    These labels are retrieval hints only. They are deliberately multi-label,
    conservative, and do not assign accounting or investment meaning.
    """
    search_text = _normalize_search_text(f"{heading}\n{text}")
    topics: list[NarrativeTopic] = []
    matched: list[str] = []
    for topic, terms in _TOPIC_TERMS:
        hits = tuple(
            term for term in terms if _normalize_search_text(term) in search_text
        )
        if hits:
            topics.append(topic)
            matched.extend(hits)
    return tuple(topics), tuple(dict.fromkeys(matched))


def _is_keyword_heading(line: str) -> bool:
    """Recognize common proxy/management headings that lack SEC Item numbers."""
    cleaned = line.strip().strip("*_ ").strip()
    if not cleaned or len(cleaned) > 160 or cleaned.startswith(("-", "|", "[")):
        return False
    if cleaned.endswith((".", "?", "!")):
        return False
    normalized = _normalize_search_text(cleaned)
    return any(\n        _normalize_search_text(term) in normalized\n        for term in _PROXY_HEADING_TERMS\n    )


def _heading_from_line(line: str, line_index: int) -> _Heading | None:
    """Recognize Markdown, SEC Item/Part, and common proxy section headings."""
    cleaned = line.strip()
    if not cleaned:
        return None

    markdown = _MARKDOWN_HEADING.fullmatch(cleaned)
    markdown_level = len(markdown.group("marks")) if markdown else 0
    candidate = markdown.group("title").strip() if markdown else cleaned
    item = _SEC_ITEM_HEADING.fullmatch(candidate)
    if item is not None:
        title = f"Item {item.group('number')}"
        if item.group("title"):
            title = f"{title}. {item.group('title').strip()}"
        return _Heading(
            line_index,
            markdown_level or 2,
            title,
            "sec_item",
        )

    part = _SEC_PART_HEADING.fullmatch(candidate)
    if part is not None:
        title = f"Part {part.group('part').upper()}"
        if part.group("title"):
            title = f"{title}. {part.group('title').strip()}"
        return _Heading(
            line_index,
            markdown_level or 1,
            title,
            "sec_part",
        )

    if markdown is not None:
        return _Heading(
            line_index,
            markdown_level,
            candidate,
            "markdown",
        )

    if _is_keyword_heading(cleaned):
        return _Heading(line_index, 2, candidate.strip("*_ "), "keyword")
    return None


def _find_headings(lines: list[str]) -> tuple[_Heading, ...]:
    """Find section boundaries without interpreting ordinary prose as headings."""
    headings: list[_Heading] = []
    for index, line in enumerate(lines):
        heading = _heading_from_line(line, index)
        if heading is not None:
            headings.append(heading)
    return tuple(headings)


def _slug(value: str) -> str:
    """Create a stable readable section identifier from heading text."""
    slug = re.sub(r"[^a-z0-9]+", "-", value.casefold()).strip("-")
    return slug or "section"


def _split_sections(
    document: _NarrativeDocument,
) -> tuple[SecFilingNarrativeSection, ...]:
    """Split one already-extracted document into source-line-addressable sections."""
    lines = document.content.splitlines()
    headings = _find_headings(lines)
    sections: list[SecFilingNarrativeSection] = []
    stack: list[tuple[int, str]] = []

    def add_section(
        *,
        order: int,
        heading: str,
        heading_kind: Literal[\n            "markdown", "sec_item", "sec_part", "keyword", "document"\n        ],
        level: int,
        heading_path: tuple[str, ...],
        start_index: int,
        end_index: int,
    ) -> None:
        body_lines = lines[start_index : end_index + 1]
        while body_lines and not body_lines[0].strip():
            body_lines.pop(0)
            start_index += 1
        while body_lines and not body_lines[-1].strip():
            body_lines.pop()
            end_index -= 1
        body = "\n".join(body_lines).strip()
        line_start = min(start_index + 1, len(lines) or 1)
        line_end = max(line_start, end_index + 1)
        topics, matched_terms = _classify_section(heading, body)
        section_id = f"{_slug(heading)}-{order:04d}"
        sections.append(
            SecFilingNarrativeSection(
                accession_number=document.filing.accession_number,
                issuer_cik=document.filing.cik,
                issuer_name="",
                form=document.filing.form,
                filing_date=document.filing.filing_date,
                report_date=document.filing.report_date,
                primary_document=document.filing.primary_document,
                filename=document.filename,
                is_primary=document.is_primary,
                content_type=document.content_type,
                extraction_status=document.extraction_status,
                section_order=order,
                section_id=section_id,
                heading=heading,
                heading_kind=heading_kind,
                heading_level=level,
                heading_path=heading_path,
                line_start=line_start,
                line_end=line_end,
                text=body,
                topics=topics,
                matched_terms=matched_terms,
                source_url=document.source.url,
                source_sha256=document.source.sha256,
            )
        )

    if not headings:
        if lines or document.content.strip():
            add_section(
                order=1,
                heading="Document text",
                heading_kind="document",
                level=0,
                heading_path=("Document text",),
                start_index=0,
                end_index=max(0, len(lines) - 1),
            )
        return tuple(sections)

    first_heading = headings[0]
    if any(line.strip() for line in lines[: first_heading.line_index]):
        add_section(
            order=1,
            heading="Document opening",
            heading_kind="document",
            level=0,
            heading_path=("Document opening",),
            start_index=0,
            end_index=first_heading.line_index - 1,
        )

    for heading_index, heading in enumerate(headings):
        next_start = (
            headings[heading_index + 1].line_index
            if heading_index + 1 < len(headings)
            else len(lines)
        )
        while stack and stack[-1][0] >= heading.level:
            stack.pop()
        stack.append((heading.level, heading.title))
        heading_path = tuple(item[1] for item in stack)
        add_section(
            order=len(sections) + 1,
            heading=heading.title,
            heading_kind=heading.kind,
            level=heading.level,
            heading_path=heading_path,
            start_index=heading.line_index + 1,
            end_index=next_start - 1,
        )
    return tuple(sections)


def _primary_documents(
    collection: SecFilingDocuments,
) -> tuple[tuple[_NarrativeDocument, ...], tuple[str, ...]]:
    """Adapt primary filing-document results to the shared narrative source."""
    documents = tuple(
        _NarrativeDocument(
            filing=document.filing,
            filename=document.filing.primary_document,
            content=document.content,
            content_type=document.content_type,
            extraction_status="primary_document_extracted",
            is_primary=True,
            source=document.source,
        )
        for document in collection.documents
        if document.content.strip()
    )
    warnings = list(collection.warnings)
    if len(documents) != len(collection.documents):
        warnings.append(\n            "One or more primary filing documents had empty extracted text."\n        )
    return documents, tuple(warnings)


def _archive_documents(
    collection: SecFilingArchiveCollection,
) -> tuple[tuple[_NarrativeDocument, ...], tuple[str, ...]]:
    """Select readable narrative artifacts and report excluded extraction states."""
    documents: list[_NarrativeDocument] = []
    warnings = list(collection.warnings)
    for archive in collection.documents:
        accession_text_name = (
            f"{archive.filing.accession_number.replace('-', '')}.txt"
        )
        for artifact in archive.artifacts:
            if artifact.filename.casefold() == accession_text_name.casefold():
                # This is EDGAR's full-submission wrapper, not an individual
                # narrative exhibit. The primary document is indexed separately.
                continue
            if artifact.extraction_status not in _EXTRACTED_STATUSES:
                if artifact.extraction_status not in {
                    "skipped_per_file_limit",
                    "skipped_total_byte_limit",
                }:
                    warnings.append(
                        f"{archive.filing.accession_number} {artifact.filename}: "
                        f"narrative extraction unavailable "
                        f"({artifact.extraction_status})."
                    )
                continue
            if artifact.source is None or not artifact.content.strip():
                warnings.append(
                    f"{archive.filing.accession_number} {artifact.filename}: "
                    "extracted artifact has no source or text."
                )
                continue
            documents.append(
                _NarrativeDocument(
                    filing=archive.filing,
                    filename=artifact.filename,
                    content=artifact.content,
                    content_type=artifact.content_type or "",
                    extraction_status=artifact.extraction_status,
                    is_primary=artifact.is_primary,
                    source=artifact.source,
                )
            )
    return tuple(documents), tuple(dict.fromkeys(warnings))


def index_sec_filing_narratives(
    collection: SecFilingDocuments | SecFilingArchiveCollection,
) -> SecFilingNarrativeIndex:
    """Create source-linked sections from SEC primary documents or archive artifacts.

    Input documents must already have been fetched and extracted by the existing
    SEC collectors. Each section retains its accession, filing dates, filename,
    source URL/hash, heading path and line range in the extracted text. Markdown
    headings, SEC Item/Part headings and a conservative set of common proxy
    headings are recognized. Topic labels are retrieval hints, not summaries or
    accounting conclusions.
    """
    if isinstance(collection, SecFilingDocuments):
        documents, initial_warnings = _primary_documents(collection)
        issuer = collection.issuer
    elif isinstance(collection, SecFilingArchiveCollection):
        documents, initial_warnings = _archive_documents(collection)
        issuer = collection.issuer
    else:
        raise TypeError(
            "collection must be SecFilingDocuments or SecFilingArchiveCollection"
        )

    sections: list[SecFilingNarrativeSection] = []
    for document in documents:
        for section in _split_sections(document):
            sections.append(replace(section, issuer_name=issuer.name))

    warnings = list(initial_warnings)
    if not documents:
        warnings.append(
            "No readable SEC narrative documents were available for indexing."
        )
    return SecFilingNarrativeIndex(
        issuer_cik=issuer.cik,
        issuer_name=issuer.name,
        source_document_count=len(documents),
        sections=tuple(sections),
        warnings=tuple(dict.fromkeys(warnings)),
    )


__all__ = [
    "NarrativeTopic",
    "SecFilingNarrativeIndex",
    "SecFilingNarrativeSection",
    "index_sec_filing_narratives",
]
