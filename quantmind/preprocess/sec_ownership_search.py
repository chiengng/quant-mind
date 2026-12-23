"""Source-faithful parsing of SEC EDGAR Full-Text Search ownership candidates.

The SEC Full-Text Search JSON endpoint is the backend of EDGAR's search UI,
not a formally documented developer API. Keep its response handling isolated
and preserve query and response provenance so callers can audit discovery.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from typing import Any

from .sec_edgar import (
    SecFiling,
    SecFilingArchive,
    SecFilingDocument,
    SecIssuer,
    SecSource,
)

OWNERSHIP_FORMS = ("SC 13D", "SC 13D/A", "SC 13G", "SC 13G/A")
SEC_EFTS_SEARCH_URL = "https://efts.sec.gov/LATEST/search-index"


@dataclass(frozen=True, slots=True)
class SecOwnershipSearchHit:
    """One matching EDGAR document, not necessarily one unique filing."""

    accession_number: str
    filer_cik: str
    filer_ciks: tuple[str, ...]
    form: str
    root_form: str
    filing_date: date
    report_date: date | None
    filename: str
    document_type: str | None
    document_description: str | None
    display_names: tuple[str, ...]
    document_url: str
    query: str
    source: SecSource


@dataclass(frozen=True, slots=True)
class SecOwnershipSearchPage:
    """One raw search page and its source-faithful document hits."""

    query: str
    offset: int
    total: int
    total_relation: str
    hits: tuple[SecOwnershipSearchHit, ...]
    source: SecSource


@dataclass(frozen=True, slots=True)
class SecOwnershipSearchCollection:
    """Cross-filer Schedule 13D/G search results for an issuer's identifiers."""

    queries: tuple[str, ...]
    pages: tuple[SecOwnershipSearchPage, ...]
    hits: tuple[SecOwnershipSearchHit, ...]
    sources: tuple[SecSource, ...]
    warnings: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class SecOwnershipCandidateDocument:
    """One search-hit filing and separately identified original SEC documents."""

    search_hit: SecOwnershipSearchHit
    filing: SecFiling
    primary_document: SecFilingDocument | None
    matched_document: SecFilingDocument | None
    archive: SecFilingArchive | None = None
    submission_sources: tuple[SecSource, ...] = ()
    primary_document_resolved: bool = False


@dataclass(frozen=True, slots=True)
class SecOwnershipCandidateDocumentsCollection:
    """Downloaded candidate documents from cross-filer Schedule 13D/G hits."""

    issuer: SecIssuer
    documents: tuple[SecOwnershipCandidateDocument, ...]
    warnings: tuple[str, ...]

    @property
    def sources(self) -> tuple[SecSource, ...]:
        """Return filing, manifest and attachment provenance in collection order."""
        sources: list[SecSource] = []
        for item in self.documents:
            sources.extend(item.submission_sources)
            if item.primary_document is not None:
                sources.append(item.primary_document.source)
            if item.matched_document is not None:
                sources.append(item.matched_document.source)
            if item.archive is not None:
                sources.append(item.archive.manifest_source)
                sources.extend(
                    artifact.source
                    for artifact in item.archive.artifacts
                    if artifact.source is not None
                )
        unique: dict[tuple[str, str], SecSource] = {}
        for source in sources:
            unique.setdefault((source.url, source.sha256), source)
        return tuple(unique.values())


def _date(value: Any) -> date | None:
    if not isinstance(value, str) or not value:
        return None
    try:
        return date.fromisoformat(value[:10])
    except ValueError:
        return None


def _cik(value: Any) -> str | None:
    text = str(value).strip() if value is not None else ""
    if not text.isdigit() or len(text) > 10:
        return None
    return text.zfill(10)


def parse_sec_ownership_search_page(
    payload: Any,
    *,
    query: str,
    offset: int,
    source: SecSource,
) -> SecOwnershipSearchPage:
    """Parse one EFTS page while retaining each document and filing locator.

    Search hits are documents. Multiple exhibits may share an accession; they
    are deliberately not collapsed here. The first CIK in the EFTS result is
    the filing entity used to construct the SEC Archives document URL. All
    reported CIKs are retained because joint reporting persons may be present.
    """
    if not isinstance(payload, dict):
        raise ValueError("SEC full-text search response must be an object")
    hits_block = payload.get("hits")
    if not isinstance(hits_block, dict):
        raise ValueError("SEC full-text search response has no hits object")
    total_block = hits_block.get("total", 0)
    if isinstance(total_block, dict):
        total = total_block.get("value", 0)
        relation = total_block.get("relation", "eq")
    else:
        total, relation = total_block, "eq"
    if not isinstance(total, int) or isinstance(total, bool) or total < 0:
        raise ValueError(
            "SEC full-text search total must be a non-negative integer"
        )
    if not isinstance(relation, str):
        relation = "unknown"
    rows = hits_block.get("hits")
    if not isinstance(rows, list):
        raise ValueError("SEC full-text search hits must be a list")

    parsed: list[SecOwnershipSearchHit] = []
    for row in rows:
        if not isinstance(row, dict):
            continue
        source_row = row.get("_source")
        identifier = row.get("_id")
        if not isinstance(source_row, dict) or not isinstance(identifier, str):
            continue
        accession_from_id, separator, filename = identifier.partition(":")
        accession = source_row.get("adsh") or accession_from_id
        form = source_row.get("form")
        filed = _date(source_row.get("file_date"))
        raw_ciks = source_row.get("ciks")
        if not isinstance(raw_ciks, list):
            raw_ciks = []
        ciks = tuple(dict.fromkeys(c for item in raw_ciks if (c := _cik(item))))
        if (
            not separator
            or not isinstance(accession, str)
            or accession != accession_from_id
            or not filename
            or "/" in filename
            or "\\" in filename
            or not ciks
            or not isinstance(form, str)
            or form not in OWNERSHIP_FORMS
            or filed is None
        ):
            continue
        accession_digits = accession.replace("-", "")
        if not accession_digits.isdigit():
            continue
        report_date = _date(source_row.get("period_ending"))
        filing = SecFiling(
            cik=ciks[0],
            accession_number=accession,
            form=form,
            filing_date=filed,
            report_date=report_date,
            primary_document=filename,
        )
        url = filing.document_url
        display_names = source_row.get("display_names")
        if not isinstance(display_names, list):
            display_names = []
        raw_root_forms = source_row.get("root_forms")
        root_form = (
            str(raw_root_forms[0])
            if isinstance(raw_root_forms, list) and raw_root_forms
            else form.split("/", 1)[0]
        )
        parsed.append(
            SecOwnershipSearchHit(
                accession_number=accession,
                filer_cik=ciks[0],
                filer_ciks=ciks,
                form=form,
                root_form=root_form,
                filing_date=filed,
                report_date=report_date,
                filename=filename,
                document_type=(
                    source_row.get("file_type")
                    if isinstance(source_row.get("file_type"), str)
                    else None
                ),
                document_description=(
                    source_row.get("file_description")
                    if isinstance(source_row.get("file_description"), str)
                    else None
                ),
                display_names=tuple(
                    str(value)
                    for value in display_names
                    if isinstance(value, str)
                ),
                document_url=url,
                query=query,
                source=source,
            )
        )
    return SecOwnershipSearchPage(
        query=query,
        offset=offset,
        total=total,
        total_relation=relation,
        hits=tuple(parsed),
        source=source,
    )
