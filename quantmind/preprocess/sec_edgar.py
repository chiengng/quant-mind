"""SEC EDGAR submissions, Company Facts, and filing-document ingestion.

The SEC's public JSON APIs require no API key. Values remain Decimal and each
fact retains its taxonomy, tag, unit, period, accession and filing provenance.
Company Facts omits custom taxonomy facts and dimensional disclosures.
"""

from __future__ import annotations

import asyncio
import hashlib
import re
import tempfile
import threading
import time
from collections import deque
from dataclasses import dataclass
from datetime import date, datetime, timezone
from decimal import Decimal, InvalidOperation
from email.utils import parseaddr
from types import TracebackType
from typing import Any, BinaryIO, Literal
from urllib.parse import quote, unquote, urljoin, urlsplit

import httpx

from quantmind.preprocess.format.html import html_to_markdown
from quantmind.preprocess.sec_filing_archive import (
    SecFilingArchiveEntry,
    extract_filing_artifact,
    parse_filing_archive_index,
)
from quantmind.preprocess.sec_inline_xbrl import (
    InlineXbrlData,
    parse_inline_xbrl,
)
from quantmind.preprocess.sec_taxonomy import (
    TaxonomyData,
    TaxonomyDtsReference,
    TaxonomyLabel,
    TaxonomyReference,
    TaxonomyRelationship,
    TaxonomySchema,
    build_dimensional_relationship_sets,
    build_taxonomy_relationship_networks,
    extract_linkbase_refs,
    extract_schema_refs,
    extract_taxonomy_linkbase_references,
    parse_taxonomy_linkbase,
    parse_taxonomy_reference_linkbase,
    parse_taxonomy_schema,
    validate_taxonomy_url,
)
from quantmind.preprocess.sec_xbrl_instance import XbrlInstanceData

SEC_TICKERS_URL = "https://www.sec.gov/files/company_tickers.json"
SEC_SUBMISSIONS_URL = "https://data.sec.gov/submissions/CIK{cik}.json"
SEC_SUBMISSIONS_FILE_URL = "https://data.sec.gov/submissions/{name}"
SEC_FACTS_URL = "https://data.sec.gov/api/xbrl/companyfacts/CIK{cik}.json"
SEC_FSN_DATASET_PATH = "/files/dera/data/financial-statement-notes-data-sets/"
SEC_INSIDER_TRANSACTIONS_PATH = (
    "/files/datastandardsinnovation/data/insider-transactions-data-sets/"
)
SEC_FORM13F_DATASET_PATH = (
    "/files/datastandardsinnovation/data/form-13f-data-sets/"
)
SEC_ARCHIVES_URL = (
    "https://www.sec.gov/Archives/edgar/data/{cik}/{accession}/{document}"
)
_CIK_RE = re.compile(r"^\d{1,10}$")
_EMAIL_RE = re.compile(r"^[^\s@]+@[^\s@]+\.[^\s@]+$")
_REQUIRED_SUBMISSION_FIELDS = (
    "accessionNumber",
    "filingDate",
    "form",
    "primaryDocument",
)
_STATEMENT_TAGS = {
    "revenue": (
        "RevenueFromContractWithCustomerExcludingAssessedTax",
        "Revenues",
        "SalesRevenueNet",
    ),
    "cost_of_revenue": ("CostOfRevenue", "CostOfGoodsAndServicesSold"),
    "gross_profit": ("GrossProfit",),
    "operating_income": ("OperatingIncomeLoss",),
    "net_income": ("NetIncomeLoss", "ProfitLoss"),
    "cash_and_equivalents": ("CashAndCashEquivalentsAtCarryingValue",),
    "assets": ("Assets",),
    "current_assets": ("AssetsCurrent",),
    "liabilities": ("Liabilities",),
    "current_liabilities": ("LiabilitiesCurrent",),
    "current_debt": ("LongTermDebtCurrent",),
    "long_term_debt_noncurrent": ("LongTermDebtNoncurrent",),
    "long_term_debt": ("LongTermDebt",),
    "stockholders_equity": (
        "StockholdersEquity",
        "StockholdersEquityIncludingPortionAttributableTo"
        "NoncontrollingInterest",
    ),
    "operating_cash_flow": ("NetCashProvidedByUsedInOperatingActivities",),
    "capital_expenditures": ("PaymentsToAcquirePropertyPlantAndEquipment",),
    "investing_cash_flow": ("NetCashProvidedByUsedInInvestingActivities",),
    "financing_cash_flow": ("NetCashProvidedByUsedInFinancingActivities",),
}
_TAG_TO_METRIC = {
    tag: metric for metric, tags in _STATEMENT_TAGS.items() for tag in tags
}


@dataclass(frozen=True, slots=True)
class SecIssuer:
    """SEC registrant identity resolved from ticker metadata or a CIK."""

    cik: str
    name: str
    ticker: str | None = None
    exchange: str | None = None
    sic_code: str | None = None
    sic_description: str | None = None


@dataclass(frozen=True, slots=True)
class SecFiling:
    """Filing metadata with the original SEC accession and document path."""

    cik: str
    accession_number: str
    form: str
    filing_date: date
    report_date: date | None
    primary_document: str
    primary_doc_description: str | None = None

    @property
    def document_url(self) -> str:
        """Return the canonical SEC Archives URL for this filing document."""
        document = self.primary_document.strip()
        parts = document.split("/")
        if (
            not document
            or document.startswith("/")
            or "\\" in document
            or any(part in {"", ".", ".."} for part in parts)
            or any(ord(char) < 32 for char in document)
        ):
            raise ValueError(
                "primary_document must be a safe relative SEC path"
            )
        accession = self.accession_number.replace("-", "")
        if not re.fullmatch(r"\d{1,20}", accession):
            raise ValueError("accession_number must contain only SEC digits")
        return SEC_ARCHIVES_URL.format(
            cik=int(self.cik),
            accession=accession,
            document=quote(document, safe="/"),
        )


@dataclass(frozen=True, slots=True)
class SecFact:
    """One Company Facts observation with its source filing context."""

    cik: str
    taxonomy: str
    tag: str
    label: str
    value: Decimal
    unit: str
    start: date | None
    end: date
    accession_number: str | None
    form: str | None
    filed: date | None
    fiscal_year: int | None
    fiscal_period: str | None
    frame: str | None


@dataclass(frozen=True, slots=True)
class SecFactPeriod:
    """Calendar-duration classification for one SEC fact context."""

    start: date | None
    end: date
    duration_days: int | None
    kind: Literal[
        "instant",
        "quarter_length",
        "half_year_length",
        "nine_month_length",
        "annual_length",
        "other_duration",
    ]
    classification_basis: Literal["calendar_day_count"] = "calendar_day_count"


def classify_sec_fact_period(fact: SecFact) -> SecFactPeriod:
    """Classify a fact by its reported calendar span, without inferring a fiscal quarter.

    SEC Company Facts uses no start date for instant facts. Duration bands are
    deliberately broad to accommodate 52/53-week fiscal calendars. The result
    describes length only: it does not assert that a three-month YTD fact is a
    discrete quarter or that two issuers share fiscal calendars.
    """
    if fact.start is None:
        return SecFactPeriod(
            start=None,
            end=fact.end,
            duration_days=None,
            kind="instant",
        )
    duration_days = (fact.end - fact.start).days + 1
    if duration_days <= 0:
        kind: Literal[
            "quarter_length",
            "half_year_length",
            "nine_month_length",
            "annual_length",
            "other_duration",
        ] = "other_duration"
    elif 70 <= duration_days <= 110:
        kind = "quarter_length"
    elif 150 <= duration_days <= 210:
        kind = "half_year_length"
    elif 240 <= duration_days <= 305:
        kind = "nine_month_length"
    elif 330 <= duration_days <= 400:
        kind = "annual_length"
    else:
        kind = "other_duration"
    return SecFactPeriod(
        start=fact.start,
        end=fact.end,
        duration_days=duration_days,
        kind=kind,
    )


@dataclass(frozen=True, slots=True)
class SecFactCandidateSet:
    """Canonical metric candidates sharing one issuer, unit, period and accession."""

    cik: str
    metric: str
    unit: str
    start: date | None
    end: date
    accession_number: str | None
    candidates: tuple[SecFact, ...]
    status: Literal["consistent", "conflict"]
    selected_fact: SecFact | None
    rationale: str


@dataclass(frozen=True, slots=True)
class SecSource:
    """Provenance and content hash for one retrieved SEC response."""

    url: str
    sha256: str
    retrieved_at: str


@dataclass(frozen=True, slots=True)
class SecFinancials:
    """Collected issuer filings, facts, normalized metrics, and provenance."""

    issuer: SecIssuer
    filings: tuple[SecFiling, ...]
    facts: tuple[SecFact, ...]
    normalized: tuple[tuple[str, SecFact], ...]
    sources: tuple[SecSource, ...]
    warnings: tuple[str, ...]
    fact_candidate_sets: tuple[SecFactCandidateSet, ...] = ()


@dataclass(frozen=True, slots=True)
class SecFilingDocument:
    """Extracted primary filing document with a hash of the original bytes."""

    filing: SecFiling
    content: str
    content_type: str
    source: SecSource


@dataclass(frozen=True, slots=True)
class SecFilingDocuments:
    """Primary filing documents retrieved for one issuer."""

    issuer: SecIssuer
    documents: tuple[SecFilingDocument, ...]
    sources: tuple[SecSource, ...]
    warnings: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class SecFilingArchiveArtifact:
    """One document or data file published in a filing accession folder."""

    filing: SecFiling
    filename: str
    declared_size: int | None
    content_type: str | None
    content: str
    extraction_status: str
    source: SecSource | None
    is_primary: bool
    error: str | None = None
    raw_content: bytes | None = None


@dataclass(frozen=True, slots=True)
class SecFilingArchive:
    """Bounded extraction of every selected document in one SEC filing folder."""

    filing: SecFiling
    manifest_source: SecSource
    listed_file_count: int
    downloaded_bytes: int
    artifacts: tuple[SecFilingArchiveArtifact, ...]
    warnings: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class SecFilingArchiveCollection:
    """Filing archive extractions for a bounded set of issuer filings."""

    issuer: SecIssuer
    documents: tuple[SecFilingArchive, ...]
    sources: tuple[SecSource, ...]
    warnings: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class SecInlineXbrlDocument:
    """Inline XBRL facts and resources extracted from one primary filing."""

    filing: SecFiling
    data: InlineXbrlData
    source: SecSource


@dataclass(frozen=True, slots=True)
class SecInlineXbrlCollection:
    """Inline XBRL extraction results for a bounded set of issuer filings."""

    issuer: SecIssuer
    documents: tuple[SecInlineXbrlDocument, ...]
    sources: tuple[SecSource, ...]
    warnings: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class SecXbrlInstanceDocument:
    """One native XBRL instance, standalone or inside an XBRL ZIP."""

    filing: SecFiling
    filename: str
    data: XbrlInstanceData
    source: SecSource
    container_source: SecSource | None = None


@dataclass(frozen=True, slots=True)
class SecXbrlInstanceCollection:
    """Native XBRL instance extraction results for one issuer."""

    issuer: SecIssuer
    documents: tuple[SecXbrlInstanceDocument, ...]
    sources: tuple[SecSource, ...]
    warnings: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class SecFilingTaxonomy:
    """Taxonomy concepts and relationships resolved for one SEC filing."""

    filing: SecFiling
    data: TaxonomyData
    source: SecSource
    taxonomy_sources: tuple[SecSource, ...]


@dataclass(frozen=True, slots=True)
class SecTaxonomyCollection:
    """Taxonomy extraction results for a bounded set of issuer filings."""

    issuer: SecIssuer
    documents: tuple[SecFilingTaxonomy, ...]
    sources: tuple[SecSource, ...]
    warnings: tuple[str, ...]


def _parse_date(value: Any) -> date | None:
    if not isinstance(value, str) or not value:
        return None
    try:
        return date.fromisoformat(value[:10])
    except ValueError:
        return None


def parse_ticker_mapping(payload: Any) -> dict[str, SecIssuer]:
    """Parse SEC company_tickers.json into a normalized ticker lookup."""
    if not isinstance(payload, dict):
        raise ValueError("ticker mapping must be a JSON object")
    result: dict[str, SecIssuer] = {}
    for item in payload.values():
        if not isinstance(item, dict):
            continue
        ticker = str(item.get("ticker", "")).strip().upper()
        cik = str(item.get("cik_str", "")).strip()
        name = str(item.get("title", "")).strip()
        if ticker and _CIK_RE.fullmatch(cik) and name:
            result[ticker] = SecIssuer(
                cik=cik.zfill(10), name=name, ticker=ticker
            )
    return result


def enrich_issuer_from_submissions(
    issuer: SecIssuer, payload: Any
) -> SecIssuer:
    """Attach the issuer-level SIC profile published in SEC submissions.

    Missing or malformed optional profile fields remain None. The SEC
    submissions response is the source of the classification, not a
    replacement for the registrant identity already resolved from tickers.
    """
    if not isinstance(payload, dict):
        raise ValueError("submissions payload must be a JSON object")
    raw_sic = payload.get("sic")
    sic_code = (
        str(raw_sic).strip().zfill(4)
        if isinstance(raw_sic, (str, int))
        and str(raw_sic).strip().isdigit()
        and len(str(raw_sic).strip()) <= 4
        else None
    )
    raw_description = payload.get("sicDescription")
    sic_description = (
        raw_description.strip()
        if isinstance(raw_description, str) and raw_description.strip()
        else None
    )
    raw_name = payload.get("name")
    name = (
        raw_name.strip()
        if isinstance(raw_name, str) and raw_name.strip()
        else issuer.name
    )
    tickers = payload.get("tickers")
    exchanges = payload.get("exchanges")
    ticker = issuer.ticker
    exchange = issuer.exchange
    if isinstance(tickers, list) and tickers:
        normalized_tickers = [
            item.strip().upper()
            for item in tickers
            if isinstance(item, str) and item.strip()
        ]
        if ticker is None and normalized_tickers:
            ticker = normalized_tickers[0]
    if isinstance(exchanges, list) and exchanges:
        normalized_exchanges = [
            item.strip()
            for item in exchanges
            if isinstance(item, str) and item.strip()
        ]
        if exchange is None and normalized_exchanges:
            exchange = normalized_exchanges[0]
    return SecIssuer(
        cik=issuer.cik,
        name=name,
        ticker=ticker,
        exchange=exchange,
        sic_code=sic_code,
        sic_description=sic_description,
    )


def parse_submissions(cik: str, payload: Any) -> tuple[SecFiling, ...]:
    """Parse recent submissions and historical shards into filing records.

    SEC historical shards do not necessarily include every optional column
    present in the recent-submissions response, so only core columns determine
    the number of usable rows.
    """
    if not isinstance(payload, dict):
        raise ValueError("submissions payload must be a JSON object")
    filing_index = payload.get("filings")
    recent = (
        filing_index.get("recent") if isinstance(filing_index, dict) else None
    )
    rows = recent if isinstance(recent, dict) else payload
    if not isinstance(rows, dict):
        raise ValueError("submissions payload has no filing arrays")
    columns = {key: rows.get(key, []) for key in _REQUIRED_SUBMISSION_FIELDS}
    if any(not isinstance(value, list) for value in columns.values()):
        raise ValueError("submissions payload has invalid filing arrays")
    count = min(len(value) for value in columns.values())
    report_dates = rows.get("reportDate", [])
    descriptions = rows.get("primaryDocDescription", [])
    if not isinstance(report_dates, list):
        report_dates = []
    if not isinstance(descriptions, list):
        descriptions = []
    output: list[SecFiling] = []
    for index in range(count):
        accession = columns["accessionNumber"][index]
        form = columns["form"][index]
        filed = _parse_date(columns["filingDate"][index])
        document = columns["primaryDocument"][index]
        if not (
            isinstance(accession, str)
            and isinstance(form, str)
            and filed
            and isinstance(document, str)
            and document
        ):
            continue
        report = _parse_date(
            report_dates[index] if index < len(report_dates) else None
        )
        desc = descriptions[index] if index < len(descriptions) else None
        output.append(
            SecFiling(
                cik=cik.zfill(10),
                accession_number=accession,
                form=form,
                filing_date=filed,
                report_date=report,
                primary_document=document,
                primary_doc_description=desc if isinstance(desc, str) else None,
            )
        )
    return tuple(output)


def parse_company_facts(cik: str, payload: Any) -> tuple[SecFact, ...]:
    """Parse SEC companyfacts facts while retaining every filing context."""
    if not isinstance(payload, dict) or not isinstance(
        payload.get("facts"), dict
    ):
        raise ValueError("Company Facts payload must contain a facts object")
    facts: list[SecFact] = []
    for taxonomy, namespace in payload["facts"].items():
        if not isinstance(namespace, dict):
            continue
        for tag, definition in namespace.items():
            if not isinstance(definition, dict) or not isinstance(
                definition.get("units"), dict
            ):
                continue
            label = str(definition.get("label") or tag)
            for unit, observations in definition["units"].items():
                if not isinstance(observations, list):
                    continue
                for item in observations:
                    if not isinstance(item, dict):
                        continue
                    end = _parse_date(item.get("end"))
                    raw_value = item.get("val")
                    if end is None or isinstance(raw_value, bool):
                        continue
                    try:
                        value = Decimal(str(raw_value))
                    except (InvalidOperation, ValueError):
                        continue
                    if not value.is_finite():
                        continue
                    start = _parse_date(item.get("start"))
                    facts.append(
                        SecFact(
                            cik=cik.zfill(10),
                            taxonomy=str(taxonomy),
                            tag=str(tag),
                            label=label,
                            value=value,
                            unit=str(unit),
                            start=start,
                            end=end,
                            accession_number=item.get("accn"),
                            form=item.get("form"),
                            filed=_parse_date(item.get("filed")),
                            fiscal_year=(
                                item.get("fy")
                                if isinstance(item.get("fy"), int)
                                else None
                            ),
                            fiscal_period=(
                                item.get("fp")
                                if isinstance(item.get("fp"), str)
                                else None
                            ),
                            frame=(
                                item.get("frame")
                                if isinstance(item.get("frame"), str)
                                else None
                            ),
                        )
                    )
    return tuple(facts)


def compare_sec_fact_candidates(
    facts: tuple[SecFact, ...],
) -> tuple[SecFactCandidateSet, ...]:
    """Group canonical facts and expose unresolved same-context conflicts.

    Candidates are grouped by metric, unit, duration/instant period and filing
    accession. A preferred tag is selected only when every candidate in the
    group agrees numerically. Conflicting values remain visible with no
    selected fact; this function does not choose which disclosure is correct.
    """
    rank = {
        tag: index
        for metric_tags in _STATEMENT_TAGS.values()
        for index, tag in enumerate(metric_tags)
    }
    grouped: dict[tuple[Any, ...], list[SecFact]] = {}
    for fact in facts:
        if fact.taxonomy != "us-gaap" or fact.tag not in _TAG_TO_METRIC:
            continue
        metric = _TAG_TO_METRIC[fact.tag]
        key = (
            fact.cik,
            metric,
            fact.unit,
            fact.start,
            fact.end,
            fact.accession_number,
        )
        grouped.setdefault(key, []).append(fact)

    output: list[SecFactCandidateSet] = []
    for key, candidates in grouped.items():
        cik, metric, unit, start, end, accession = key
        ordered = tuple(sorted(candidates, key=lambda item: rank[item.tag]))
        values = {item.value for item in ordered}
        if len(values) == 1:
            selected = ordered[0]
            status: Literal["consistent", "conflict"] = "consistent"
            rationale = (
                "Candidate values agree; preferred US-GAAP tag order selected "
                "the representative observation."
            )
        else:
            selected = None
            status = "conflict"
            rationale = (
                "Candidate values disagree within the same metric, unit, "
                "period and accession; analyst review is required."
            )
        output.append(
            SecFactCandidateSet(
                cik=cik,
                metric=metric,
                unit=unit,
                start=start,
                end=end,
                accession_number=accession,
                candidates=ordered,
                status=status,
                selected_fact=selected,
                rationale=rationale,
            )
        )
    return tuple(
        sorted(
            output,
            key=lambda item: (
                item.cik,
                item.metric,
                item.end,
                item.start or item.end,
                item.accession_number or "",
            ),
        )
    )


def normalize_sec_facts(
    facts: tuple[SecFact, ...],
) -> tuple[tuple[str, SecFact], ...]:
    """Return only conflict-free canonical US-GAAP observations.

    No unit conversion, quarter derivation, or guessing is performed.
    Same-context conflicts are excluded from normalized output and remain
    available through :func:`compare_sec_fact_candidates`.
    """
    normalized: list[tuple[str, SecFact]] = []
    for item in compare_sec_fact_candidates(facts):
        if item.selected_fact is not None:
            normalized.append((item.metric, item.selected_fact))
    return tuple(normalized)


def filter_sec_filings(
    filings: tuple[SecFiling, ...],
    *,
    forms: tuple[str, ...] = ("10-K", "10-Q"),
    start_date: date | None = None,
    end_date: date | None = None,
) -> tuple[SecFiling, ...]:
    """Filter filings without collapsing amendments or duplicate periods."""
    allowed = set(forms)
    return tuple(
        f
        for f in filings
        if f.form in allowed
        and (start_date is None or f.filing_date >= start_date)
        and (end_date is None or f.filing_date <= end_date)
    )


class SecEdgarClient:
    """Small async SEC client with explicit identity and conservative pacing."""

    _pace_lock = threading.Lock()
    _next_request_at = 0.0

    def __init__(
        self,
        *,
        user_agent: str,
        timeout: float = 30.0,
        max_bytes: int = 100_000_000,
        min_interval: float = 0.12,
    ) -> None:
        _, address = parseaddr(user_agent)
        if not _EMAIL_RE.fullmatch(address):
            address = user_agent.strip().rsplit(maxsplit=1)[-1].strip("<>")
        if not user_agent.strip() or not _EMAIL_RE.fullmatch(address):
            raise ValueError(
                "user_agent must identify the application and a contact email"
            )
        if timeout <= 0 or max_bytes <= 0 or min_interval < 0.1:
            raise ValueError(
                "timeout/max_bytes must be positive and min_interval >= 0.1"
            )
        self.user_agent, self.timeout = user_agent, timeout
        self.max_bytes, self.min_interval = max_bytes, min_interval
        self._client: httpx.AsyncClient | None = None
        self._tickers: dict[str, SecIssuer] | None = None

    async def __aenter__(self) -> "SecEdgarClient":
        self._client = httpx.AsyncClient(
            timeout=self.timeout, follow_redirects=True
        )
        return self

    async def __aexit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        traceback: TracebackType | None,
    ) -> None:
        if self._client is not None:
            await self._client.aclose()
            self._client = None

    async def _pace(self) -> None:
        """Wait for the shared SEC request slot."""
        with self._pace_lock:
            now = time.monotonic()
            delay = max(0.0, self._next_request_at - now)
            type(self)._next_request_at = (
                max(now, self._next_request_at) + self.min_interval
            )
        if delay > 0:
            await asyncio.sleep(delay)

    async def get_json(self, url: str) -> tuple[Any, SecSource]:
        if self._client is None:
            raise RuntimeError(
                "SecEdgarClient must be used as an async context manager"
            )
        await self._pace()
        response = await self._client.get(
            url, headers={"User-Agent": self.user_agent}
        )
        response.raise_for_status()
        if len(response.content) > self.max_bytes:
            raise ValueError(f"SEC response exceeds max_bytes={self.max_bytes}")
        raw = response.content
        payload = response.json()
        source = SecSource(
            url=url,
            sha256=hashlib.sha256(raw).hexdigest(),
            retrieved_at=datetime.now(timezone.utc).isoformat(),
        )
        return payload, source

    async def get_text(self, url: str) -> tuple[str, SecSource]:
        """Fetch bounded text from an official SEC HTML or text endpoint."""
        if self._client is None:
            raise RuntimeError(
                "SecEdgarClient must be used as an async context manager"
            )
        try:
            parsed = urlsplit(url)
            port = parsed.port
        except ValueError as exc:
            raise ValueError("SEC text URL has an invalid authority") from exc
        if (
            parsed.scheme != "https"
            or parsed.hostname not in {"www.sec.gov", "sec.gov"}
            or port not in (None, 443)
            or parsed.username is not None
            or parsed.password is not None
            or parsed.fragment
        ):
            raise ValueError("SEC text URL must be an HTTPS sec.gov URL")
        for redirect_count in range(6):
            await self._pace()
            response = await self._client.get(
                url,
                headers={"User-Agent": self.user_agent},
                follow_redirects=False,
            )
            if response.is_redirect:
                location = response.headers.get("location")
                if not location:
                    raise ValueError("SEC text redirect omitted its Location")
                redirect_url = urljoin(str(response.url), location)
                final = urlsplit(redirect_url)
                if (
                    final.scheme != "https"
                    or final.hostname not in {"www.sec.gov", "sec.gov"}
                    or final.port not in (None, 443)
                    or final.username is not None
                    or final.password is not None
                ):
                    raise ValueError("SEC text URL redirected outside sec.gov")
                if redirect_count == 5:
                    raise ValueError("Too many SEC text URL redirects")
                url = redirect_url
                continue
            response.raise_for_status()
            final = urlsplit(str(response.url))
            if (
                final.scheme != "https"
                or final.hostname not in {"www.sec.gov", "sec.gov"}
                or final.port not in (None, 443)
            ):
                raise ValueError("SEC text URL redirected outside sec.gov")
            break
        else:
            raise ValueError("Too many SEC text URL redirects")
        raw = response.content
        if len(raw) > self.max_bytes:
            raise ValueError(f"SEC response exceeds max_bytes={self.max_bytes}")
        source = SecSource(
            url=str(response.url),
            sha256=hashlib.sha256(raw).hexdigest(),
            retrieved_at=datetime.now(timezone.utc).isoformat(),
        )
        return raw.decode(
            response.encoding or "utf-8", errors="replace"
        ), source

    @staticmethod
    def _validate_sec_dataset_url(
        url: str, *, path_prefix: str, dataset_name: str
    ) -> None:
        """Allow only ZIP downloads from one official SEC data-set path."""
        try:
            parsed = urlsplit(url)
            port = parsed.port
        except ValueError as exc:
            raise ValueError(
                f"{dataset_name} URL has an invalid port or authority"
            ) from exc
        if (
            parsed.scheme != "https"
            or parsed.hostname not in {"www.sec.gov", "sec.gov"}
            or port not in (None, 443)
            or parsed.username is not None
            or parsed.password is not None
            or not re.fullmatch(
                re.escape(path_prefix) + r"[A-Za-z0-9_-]+\.zip",
                parsed.path,
                flags=re.IGNORECASE,
            )
            or parsed.query
            or parsed.fragment
        ):
            raise ValueError(
                f"{dataset_name} URL must be an HTTPS SEC ZIP "
                "under its official data-set path"
            )

    @staticmethod
    def _validate_fsn_dataset_url(url: str) -> None:
        """Compatibility wrapper for the Financial Statement and Notes URL."""
        SecEdgarClient._validate_sec_dataset_url(
            url,
            path_prefix=SEC_FSN_DATASET_PATH,
            dataset_name="Financial Statement and Notes",
        )

    async def _download_sec_dataset_archive(
        self,
        url: str,
        *,
        max_bytes: int,
        path_prefix: str,
        dataset_name: str,
    ) -> tuple[BinaryIO, SecSource]:
        """Stream a bounded SEC ZIP to a seekable disk file and hash its bytes."""
        if self._client is None:
            raise RuntimeError(
                "SecEdgarClient must be used as an async context manager"
            )
        if max_bytes <= 0:
            raise ValueError("max_bytes must be positive")
        self._validate_sec_dataset_url(
            url, path_prefix=path_prefix, dataset_name=dataset_name
        )
        output = tempfile.TemporaryFile(mode="w+b")
        digest = hashlib.sha256()
        received = 0
        try:
            for redirect_count in range(6):
                await self._pace()
                async with self._client.stream(
                    "GET",
                    url,
                    headers={"User-Agent": self.user_agent},
                    follow_redirects=False,
                ) as response:
                    if response.is_redirect:
                        location = response.headers.get("location")
                        if not location:
                            raise ValueError(
                                f"{dataset_name} redirect omitted its Location"
                            )
                        redirect_url = urljoin(str(response.url), location)
                        self._validate_sec_dataset_url(
                            redirect_url,
                            path_prefix=path_prefix,
                            dataset_name=dataset_name,
                        )
                        if redirect_count == 5:
                            raise ValueError(
                                f"Too many {dataset_name} download redirects"
                            )
                        url = redirect_url
                        continue
                    response.raise_for_status()
                    self._validate_sec_dataset_url(
                        str(response.url),
                        path_prefix=path_prefix,
                        dataset_name=dataset_name,
                    )
                    content_length = response.headers.get("content-length")
                    if content_length:
                        try:
                            declared_size = int(content_length)
                        except ValueError:
                            declared_size = 0
                        if declared_size > max_bytes:
                            raise ValueError(
                                f"{dataset_name} archive declares "
                                f"{declared_size} bytes; limit is {max_bytes}"
                            )
                    async for chunk in response.aiter_bytes():
                        received += len(chunk)
                        if received > max_bytes:
                            raise ValueError(
                                f"{dataset_name} archive exceeds "
                                f"max_bytes={max_bytes}"
                            )
                        digest.update(chunk)
                        output.write(chunk)
                    output.flush()
                    output.seek(0)
                    source = SecSource(
                        url=str(response.url),
                        sha256=digest.hexdigest(),
                        retrieved_at=datetime.now(timezone.utc).isoformat(),
                    )
                    return output, source
            raise ValueError(f"Too many {dataset_name} download redirects")
        except BaseException:
            output.close()
            raise

    async def get_sec_financial_statement_notes_archive(
        self, url: str, *, max_bytes: int
    ) -> tuple[BinaryIO, SecSource]:
        """Download the bounded SEC Financial Statement and Notes ZIP."""
        return await self._download_sec_dataset_archive(
            url,
            max_bytes=max_bytes,
            path_prefix=SEC_FSN_DATASET_PATH,
            dataset_name="Financial Statement and Notes",
        )

    async def get_sec_insider_transactions_archive(
        self, url: str, *, max_bytes: int
    ) -> tuple[BinaryIO, SecSource]:
        """Download one bounded quarterly SEC Forms 3/4/5 ZIP."""
        return await self._download_sec_dataset_archive(
            url,
            max_bytes=max_bytes,
            path_prefix=SEC_INSIDER_TRANSACTIONS_PATH,
            dataset_name="Insider Transactions",
        )

    async def get_sec_form13f_archive(
        self, url: str, *, max_bytes: int
    ) -> tuple[BinaryIO, SecSource]:
        """Download one bounded quarterly SEC Form 13F ZIP."""
        return await self._download_sec_dataset_archive(
            url,
            max_bytes=max_bytes,
            path_prefix=SEC_FORM13F_DATASET_PATH,
            dataset_name="Form 13F",
        )

    async def _get_filing_payload(
        self,
        filing: SecFiling,
        *,
        max_bytes: int | None = None,
    ) -> tuple[bytes, str, str, str]:
        """Fetch bounded original bytes, constraining redirects to SEC HTTPS."""
        if self._client is None:
            raise RuntimeError(
                "SecEdgarClient must be used as an async context manager"
            )
        byte_limit = self.max_bytes if max_bytes is None else max_bytes
        if byte_limit <= 0:
            raise ValueError("max_bytes must be positive")
        url = filing.document_url
        chunks: list[bytes] = []
        received = 0
        for redirect_count in range(6):
            await self._pace()
            async with self._client.stream(
                "GET",
                url,
                headers={"User-Agent": self.user_agent},
                follow_redirects=False,
            ) as response:
                if response.is_redirect:
                    location = response.headers.get("location")
                    if not location:
                        raise ValueError(
                            "SEC filing document redirect omitted its Location"
                        )
                    redirect_url = urljoin(str(response.url), location)
                    parsed_url = urlsplit(redirect_url)
                    if (
                        parsed_url.scheme != "https"
                        or parsed_url.hostname not in {"www.sec.gov", "sec.gov"}
                        or parsed_url.port not in (None, 443)
                        or parsed_url.username is not None
                        or parsed_url.password is not None
                    ):
                        raise ValueError(
                            "SEC filing document redirect target is not an "
                            "allowed SEC URL"
                        )
                    if redirect_count == 5:
                        raise ValueError(
                            "Too many SEC filing document redirects"
                        )
                    url = redirect_url
                    continue
                response.raise_for_status()
                host = urlsplit(str(response.url)).hostname
                if host not in {"www.sec.gov", "sec.gov"}:
                    raise ValueError(
                        "SEC filing document redirected outside sec.gov"
                    )
                async for chunk in response.aiter_bytes():
                    received += len(chunk)
                    if received > byte_limit:
                        raise ValueError(
                            f"SEC filing document exceeds max_bytes={byte_limit}"
                        )
                    chunks.append(chunk)
                content_type = (
                    response.headers.get("content-type", "")
                    .split(";", 1)[0]
                    .strip()
                    .lower()
                )
                encoding = response.encoding or "utf-8"
                resolved_url = str(response.url)
                return b"".join(chunks), content_type, encoding, resolved_url
        raise ValueError("Too many SEC filing document redirects")

    @staticmethod
    def _filing_archive_directory_url(filing: SecFiling) -> str:
        """Return the exact SEC accession directory for one filing."""
        try:
            accession = filing.accession_number.replace("-", "")
            if not re.fullmatch(r"\d{1,20}", accession):
                raise ValueError("Invalid SEC accession number")
            directory_path = (
                f"/Archives/edgar/data/{int(filing.cik)}/{accession}/"
            )
            parsed = urlsplit(filing.document_url)
        except (TypeError, ValueError) as exc:
            raise ValueError("Invalid SEC filing archive identity") from exc
        if (
            parsed.scheme != "https"
            or parsed.hostname not in {"www.sec.gov", "sec.gov"}
            or parsed.port not in (None, 443)
            or parsed.username is not None
            or parsed.password is not None
            or not parsed.path.startswith(directory_path)
        ):
            raise ValueError(
                "Filing primary document is outside its SEC accession directory"
            )
        return f"https://{parsed.hostname}{directory_path}"

    async def _get_sec_archive_payload(
        self,
        url: str,
        *,
        filing: SecFiling,
        max_bytes: int,
    ) -> tuple[bytes, str, str, str]:
        """Fetch one bounded resource without leaving its SEC accession folder."""
        if self._client is None:
            raise RuntimeError(
                "SecEdgarClient must be used as an async context manager"
            )
        if max_bytes <= 0:
            raise ValueError("max_bytes must be positive")
        archive_directory = self._filing_archive_directory_url(filing)
        directory_path = urlsplit(archive_directory).path

        def validate(candidate: str) -> str:
            try:
                parsed = urlsplit(candidate)
                port = parsed.port
                decoded_path = unquote(parsed.path)
            except ValueError as exc:
                raise ValueError("Invalid SEC filing archive URL") from exc
            relative = (
                decoded_path[len(directory_path) :]
                if decoded_path.startswith(directory_path)
                else ""
            )
            if (
                parsed.scheme != "https"
                or parsed.hostname not in {"www.sec.gov", "sec.gov"}
                or port not in (None, 443)
                or parsed.username is not None
                or parsed.password is not None
                or parsed.query
                or parsed.fragment
                or not relative
                or "\\" in relative
                or any(ord(char) < 32 for char in relative)
                or any(part in {"", ".", ".."} for part in relative.split("/"))
            ):
                raise ValueError(
                    "SEC filing archive resource must remain inside "
                    "its accession directory"
                )
            return f"https://{parsed.hostname}{parsed.path}"

        url = validate(url)
        for redirect_count in range(6):
            await self._pace()
            async with self._client.stream(
                "GET",
                url,
                headers={"User-Agent": self.user_agent},
                follow_redirects=False,
            ) as response:
                if response.is_redirect:
                    location = response.headers.get("location")
                    if not location:
                        raise ValueError(
                            "SEC archive redirect omitted its Location"
                        )
                    if redirect_count == 5:
                        raise ValueError(
                            "Too many SEC filing archive redirects"
                        )
                    url = validate(urljoin(str(response.url), location))
                    continue
                response.raise_for_status()
                resolved_url = validate(str(response.url))
                chunks: list[bytes] = []
                received = 0
                async for chunk in response.aiter_bytes():
                    received += len(chunk)
                    if received > max_bytes:
                        raise ValueError(
                            f"SEC filing archive resource exceeds max_bytes={max_bytes}"
                        )
                    chunks.append(chunk)
                content_type = (
                    response.headers.get("content-type", "")
                    .split(";", 1)[0]
                    .strip()
                    .lower()
                )
                encoding = response.encoding or "utf-8"
                return b"".join(chunks), content_type, encoding, resolved_url
        raise ValueError("Too many SEC filing archive redirects")

    async def _get_taxonomy_payload(
        self,
        url: str,
        *,
        base_url: str,
        filing_url: str,
        max_bytes: int,
    ) -> tuple[bytes, str, str, str]:
        """Fetch one allowlisted DTS document with bounded streaming."""
        if self._client is None:
            raise RuntimeError(
                "SecEdgarClient must be used as an async context manager"
            )
        if max_bytes <= 0:
            raise ValueError("max_bytes must be positive")
        url = validate_taxonomy_url(url, base_url, filing_url)
        initial_host = (urlsplit(url).hostname or "").lower()

        def validate_redirect(candidate: str, current_url: str) -> str:
            validated = validate_taxonomy_url(
                candidate, current_url, filing_url
            )
            host = (urlsplit(validated).hostname or "").lower()
            sec_scope = {"www.sec.gov", "sec.gov"}
            xbrl_scope = {"www.xbrl.org", "xbrl.org"}
            same_scope = (
                host == initial_host
                or (host in sec_scope and initial_host in sec_scope)
                or (host in xbrl_scope and initial_host in xbrl_scope)
            )
            if not same_scope:
                raise ValueError("Taxonomy redirect changed trusted host scope")
            return validated

        chunks: list[bytes] = []
        received = 0
        for redirect_count in range(6):
            await self._pace()
            async with self._client.stream(
                "GET",
                url,
                headers={"User-Agent": self.user_agent},
                follow_redirects=False,
            ) as response:
                if response.is_redirect:
                    location = response.headers.get("location")
                    if not location:
                        raise ValueError(
                            "Taxonomy redirect omitted its Location"
                        )
                    redirect_url = urljoin(str(response.url), location)
                    if redirect_count == 5:
                        raise ValueError("Too many SEC taxonomy redirects")
                    url = validate_redirect(redirect_url, str(response.url))
                    continue
                response.raise_for_status()
                resolved_url = validate_redirect(str(response.url), url)
                async for chunk in response.aiter_bytes():
                    received += len(chunk)
                    if received > max_bytes:
                        raise ValueError(
                            "SEC taxonomy document exceeds "
                            f"max_bytes={max_bytes}"
                        )
                    chunks.append(chunk)
                content_type = (
                    response.headers.get("content-type", "")
                    .split(";", 1)[0]
                    .strip()
                    .lower()
                )
                encoding = response.encoding or "utf-8"
                return b"".join(chunks), content_type, encoding, resolved_url
        raise ValueError("Too many SEC taxonomy redirects")

    async def get_filing_document(
        self,
        filing: SecFiling,
        *,
        max_bytes: int | None = None,
    ) -> SecFilingDocument:
        """Download and extract one filing's SEC-hosted primary document."""
        (
            raw,
            content_type,
            encoding,
            resolved_url,
        ) = await self._get_filing_payload(filing, max_bytes=max_bytes)
        if content_type not in {
            "text/html",
            "application/xhtml+xml",
            "text/plain",
            "text/xml",
            "application/xml",
        }:
            raise ValueError(
                f"Unsupported SEC filing content type: {content_type or 'unknown'}"
            )
        source_text = raw.decode(encoding, errors="replace")
        if content_type in {"text/html", "application/xhtml+xml"}:
            extracted = await html_to_markdown(
                source_text, strip_boilerplate=False
            )
        else:
            extracted = source_text.replace("\r\n", "\n").replace("\r", "\n")
        extracted = extracted.strip()
        if not extracted:
            raise ValueError(
                "SEC filing document contained no extractable text"
            )
        source = SecSource(
            url=resolved_url,
            sha256=hashlib.sha256(raw).hexdigest(),
            retrieved_at=datetime.now(timezone.utc).isoformat(),
        )
        return SecFilingDocument(
            filing=filing,
            content=extracted,
            content_type=content_type,
            source=source,
        )

    async def get_filing_archive(
        self,
        filing: SecFiling,
        *,
        max_artifacts: int,
        max_manifest_entries: int,
        max_artifact_bytes: int,
        max_total_artifact_bytes: int,
        max_archive_entries: int,
        max_archive_uncompressed_bytes: int,
        retain_raw_content: bool = True,
        primary_document_is_known: bool = True,
    ) -> SecFilingArchive:
        """Inventory and extract bounded documents from one SEC accession folder.

        Set primary_document_is_known=False when the filing's primary document
        cannot be resolved from SEC submission metadata. In that case no
        matched search filename is promoted to the primary-document role.
        """
        if (
            min(
                max_artifacts,
                max_manifest_entries,
                max_artifact_bytes,
                max_total_artifact_bytes,
                max_archive_entries,
                max_archive_uncompressed_bytes,
            )
            <= 0
        ):
            raise ValueError("Filing archive limits must be positive")
        base_url = self._filing_archive_directory_url(filing)
        (
            index_raw,
            _,
            _,
            index_url,
        ) = await self._get_sec_archive_payload(
            urljoin(base_url, "index.json"),
            filing=filing,
            max_bytes=min(self.max_bytes, max_artifact_bytes),
        )
        manifest_source = SecSource(
            url=index_url,
            sha256=hashlib.sha256(index_raw).hexdigest(),
            retrieved_at=datetime.now(timezone.utc).isoformat(),
        )
        entries, manifest_warnings = parse_filing_archive_index(
            index_raw, max_entries=max_manifest_entries
        )
        accession_text_name = f"{filing.accession_number.replace('-', '')}.txt"
        primary_name = filing.primary_document

        def priority(entry: SecFilingArchiveEntry) -> tuple[int, str]:
            name = entry.name
            lowered = name.lower()
            if primary_document_is_known and name == primary_name:
                rank = 0
            elif name == accession_text_name:
                rank = 1
            elif lowered.endswith("-xbrl.zip"):
                rank = 2
            elif lowered.endswith("financial_report.xlsx"):
                rank = 3
            else:
                rank = 4
            return rank, name.casefold()

        ordered = tuple(sorted(entries, key=priority))
        selected = ordered[:max_artifacts]
        warnings = list(manifest_warnings)
        if primary_document_is_known and not any(
            entry.name == primary_name for entry in entries
        ):
            warnings.append(
                "The primary filing document is not listed in the accession manifest."
            )
        elif not primary_document_is_known:
            warnings.append(
                "SEC submission metadata did not resolve the primary document; "
                "no search-hit filename was assumed to be primary."
            )
        if len(ordered) > len(selected):
            warnings.append(
                f"Filing archive lists {len(ordered)} files; only the first "
                f"{len(selected)} were selected by max_artifacts."
            )
        artifacts: list[SecFilingArchiveArtifact] = []
        downloaded_bytes = 0
        for entry in selected:
            is_primary = (
                primary_document_is_known and entry.name == primary_name
            )
            if entry.size is not None and entry.size > max_artifact_bytes:
                artifacts.append(
                    SecFilingArchiveArtifact(
                        filing,
                        entry.name,
                        entry.size,
                        None,
                        "",
                        "skipped_per_file_limit",
                        None,
                        is_primary,
                        f"Declared size exceeds {max_artifact_bytes} bytes.",
                    )
                )
                warnings.append(
                    f"Skipped {entry.name}: declared size exceeds the per-file limit."
                )
                continue
            remaining = max_total_artifact_bytes - downloaded_bytes
            if remaining <= 0:
                artifacts.append(
                    SecFilingArchiveArtifact(
                        filing,
                        entry.name,
                        entry.size,
                        None,
                        "",
                        "skipped_total_byte_limit",
                        None,
                        is_primary,
                        "Aggregate filing archive byte limit reached.",
                    )
                )
                continue
            byte_limit = min(max_artifact_bytes, remaining)
            resource_url = urljoin(base_url, quote(entry.name, safe="/"))
            try:
                (
                    raw,
                    content_type,
                    encoding,
                    resolved_url,
                ) = await self._get_sec_archive_payload(
                    resource_url, filing=filing, max_bytes=byte_limit
                )
            except (httpx.HTTPError, ValueError) as exc:
                status = (
                    "skipped_total_byte_limit"
                    if "exceeds max_bytes" in str(exc)
                    and remaining < max_artifact_bytes
                    else "download_failed"
                )
                artifacts.append(
                    SecFilingArchiveArtifact(
                        filing,
                        entry.name,
                        entry.size,
                        None,
                        "",
                        status,
                        None,
                        is_primary,
                        str(exc),
                    )
                )
                warnings.append(
                    f"Could not retrieve filing artifact {entry.name!r}: {exc}"
                )
                continue
            downloaded_bytes += len(raw)
            source = SecSource(
                url=resolved_url,
                sha256=hashlib.sha256(raw).hexdigest(),
                retrieved_at=datetime.now(timezone.utc).isoformat(),
            )
            content, extraction_status = await extract_filing_artifact(
                entry.name,
                raw,
                content_type=content_type,
                encoding=encoding,
                max_archive_entries=max_archive_entries,
                max_archive_uncompressed_bytes=max_archive_uncompressed_bytes,
            )
            if extraction_status in {
                "metadata_only_binary",
                "extraction_failed",
            }:
                warnings.append(
                    f"{entry.name}: artifact content status is {extraction_status}."
                )
            artifacts.append(
                SecFilingArchiveArtifact(
                    filing,
                    entry.name,
                    entry.size,
                    content_type,
                    content,
                    extraction_status,
                    source,
                    is_primary,
                    raw_content=raw if retain_raw_content else None,
                )
            )

        if len(entries) >= max_manifest_entries:
            warnings.append(
                "Filing archive manifest may have been truncated at "
                f"{max_manifest_entries} entries."
            )
        return SecFilingArchive(
            filing=filing,
            manifest_source=manifest_source,
            listed_file_count=len(entries),
            downloaded_bytes=downloaded_bytes,
            artifacts=tuple(artifacts),
            warnings=tuple(dict.fromkeys(warnings)),
        )

    async def get_filing_inline_xbrl(
        self,
        filing: SecFiling,
        *,
        max_bytes: int | None = None,
    ) -> SecInlineXbrlDocument:
        """Fetch and parse the original Inline XBRL markup for one filing."""
        (
            raw,
            content_type,
            encoding,
            resolved_url,
        ) = await self._get_filing_payload(filing, max_bytes=max_bytes)
        if content_type not in {"text/html", "application/xhtml+xml"}:
            raise ValueError(
                "Inline XBRL extraction requires an HTML/XHTML SEC filing "
                f"document, received {content_type or 'unknown'}"
            )
        data = parse_inline_xbrl(raw.decode(encoding, errors="replace"))
        source = SecSource(
            url=resolved_url,
            sha256=hashlib.sha256(raw).hexdigest(),
            retrieved_at=datetime.now(timezone.utc).isoformat(),
        )
        return SecInlineXbrlDocument(
            filing=filing,
            data=data,
            source=source,
        )

    async def get_filing_taxonomy(
        self,
        filing: SecFiling,
        *,
        max_document_bytes: int,
        max_taxonomy_documents: int,
        max_taxonomy_document_bytes: int,
        max_taxonomy_total_bytes: int,
    ) -> SecFilingTaxonomy:
        """Resolve a bounded DTS using XBRL schema/linkbase discovery rules.

        Dependencies are followed breadth-first from the filing's entry schema.
        Only the accession folder and explicit standard-taxonomy host/path
        allowlist are fetched. All network transfers use SEC pacing and byte
        limits; unsupported references remain visible as unresolved warnings.
        """
        (
            raw,
            content_type,
            encoding,
            resolved_url,
        ) = await self._get_filing_payload(filing, max_bytes=max_document_bytes)
        if content_type not in {"text/html", "application/xhtml+xml"}:
            raise ValueError(
                "SEC taxonomy discovery requires HTML/XHTML, received "
                f"{content_type or 'unknown'}"
            )
        primary_source = SecSource(
            url=resolved_url,
            sha256=hashlib.sha256(raw).hexdigest(),
            retrieved_at=datetime.now(timezone.utc).isoformat(),
        )
        warnings: list[str] = []
        unresolved: list[TaxonomyDtsReference] = []
        taxonomy_sources: list[SecSource] = []
        entry_urls: list[str] = []
        schema_raws: dict[str, bytes] = {}
        linkbase_raws: dict[str, bytes] = {}
        schema_queue: deque[TaxonomyDtsReference] = deque()
        linkbase_queue: deque[TaxonomyDtsReference] = deque()
        attempted: set[str] = set()
        total_bytes = 0
        byte_limit_exceeded = False
        limit_exceeded = False
        reference_limit = max_taxonomy_documents * 20
        references_queued = 0
        unresolved_limit_reached = False

        def warn_unresolved(
            reference: TaxonomyDtsReference, reason: str
        ) -> None:
            nonlocal unresolved_limit_reached
            if len(unresolved) >= reference_limit:
                if not unresolved_limit_reached:
                    warnings.append(
                        "The unresolved DTS reference output limit was "
                        "reached; additional references were omitted."
                    )
                    unresolved_limit_reached = True
                return
            unresolved.append(reference)
            warnings.append(
                f"Unresolved {reference.kind} {reference.href!r} "
                f"from {reference.source_url}: {reason}"
            )

        def enqueue(
            queue: deque[TaxonomyDtsReference],
            reference: TaxonomyDtsReference,
        ) -> None:
            nonlocal references_queued
            if references_queued >= reference_limit:
                warn_unresolved(
                    reference,
                    "the DTS reference discovery limit was reached",
                )
                return
            queue.append(reference)
            references_queued += 1

        filing_text = raw.decode(encoding, errors="replace")
        for href in extract_schema_refs(filing_text):
            enqueue(
                schema_queue,
                TaxonomyDtsReference("entry_schema", href, resolved_url),
            )
        for href in extract_linkbase_refs(filing_text):
            enqueue(
                linkbase_queue,
                TaxonomyDtsReference(
                    "instance_linkbase_ref", href, resolved_url
                ),
            )

        while schema_queue or linkbase_queue:
            is_schema = bool(schema_queue)
            reference = (
                schema_queue.popleft()
                if is_schema
                else linkbase_queue.popleft()
            )
            if not reference.href:
                warn_unresolved(reference, "schemaLocation was omitted")
                continue
            try:
                document_url = validate_taxonomy_url(
                    reference.href, reference.source_url, resolved_url
                )
            except ValueError as exc:
                warn_unresolved(reference, str(exc))
                continue
            if document_url in attempted:
                continue
            if len(attempted) >= max_taxonomy_documents:
                limit_exceeded = True
                warn_unresolved(
                    reference, "the taxonomy document limit was reached"
                )
                break
            attempted.add(document_url)
            remaining = max_taxonomy_total_bytes - total_bytes
            if remaining <= 0:
                byte_limit_exceeded = True
                warn_unresolved(
                    reference, "the aggregate taxonomy byte limit was reached"
                )
                break
            try:
                (
                    document_raw,
                    _,
                    _,
                    source_url,
                ) = await self._get_taxonomy_payload(
                    document_url,
                    base_url=reference.source_url,
                    filing_url=resolved_url,
                    max_bytes=min(max_taxonomy_document_bytes, remaining),
                )
                total_bytes += len(document_raw)
            except (httpx.HTTPError, ValueError) as exc:
                warn_unresolved(
                    reference, f"could not retrieve {document_url}: {exc}"
                )
                if "exceeds max_bytes" in str(exc):
                    byte_limit_exceeded = True
                    break
                continue

            source = SecSource(
                url=source_url,
                sha256=hashlib.sha256(document_raw).hexdigest(),
                retrieved_at=datetime.now(timezone.utc).isoformat(),
            )
            taxonomy_sources.append(source)
            if is_schema:
                schema_raws[source_url] = document_raw
                try:
                    parsed_schema = parse_taxonomy_schema(
                        document_raw, source_url=source_url
                    )
                except ValueError as exc:
                    warn_unresolved(
                        reference,
                        f"could not parse taxonomy schema {source_url}: {exc}",
                    )
                    continue
                warnings.extend(parsed_schema.warnings)
                if reference.kind == "entry_schema":
                    entry_urls.append(source_url)
                for dependency in parsed_schema.schema_references:
                    if dependency.kind == "linkbase_ref":
                        enqueue(linkbase_queue, dependency)
                    else:
                        enqueue(schema_queue, dependency)
                # Embedded linkbases may point to other schema fragments or
                # linkbase documents; include their loc/role references too.
                for dependency in extract_taxonomy_linkbase_references(
                    document_raw, source_url=source_url
                ):
                    try:
                        suffix = urlsplit(
                            urljoin(source_url, dependency.href)
                        ).path.lower()
                    except ValueError:
                        warn_unresolved(
                            dependency,
                            "DTS reference contains invalid URL syntax",
                        )
                        continue
                    if suffix.endswith(".xsd"):
                        enqueue(schema_queue, dependency)
                    elif suffix.endswith(".xml"):
                        enqueue(linkbase_queue, dependency)
                    else:
                        warn_unresolved(
                            dependency,
                            "DTS reference does not identify an XSD/XML document",
                        )
            else:
                linkbase_raws[source_url] = document_raw
                try:
                    dependencies = extract_taxonomy_linkbase_references(
                        document_raw, source_url=source_url
                    )
                except ValueError as exc:
                    warn_unresolved(
                        reference,
                        f"could not inspect linkbase dependencies in "
                        f"{source_url}: {exc}",
                    )
                    continue
                for dependency in dependencies:
                    try:
                        suffix = urlsplit(
                            urljoin(source_url, dependency.href)
                        ).path.lower()
                    except ValueError:
                        warn_unresolved(
                            dependency,
                            "DTS reference contains invalid URL syntax",
                        )
                        continue
                    if suffix.endswith(".xsd"):
                        enqueue(schema_queue, dependency)
                    elif suffix.endswith(".xml"):
                        enqueue(linkbase_queue, dependency)
                    else:
                        warn_unresolved(
                            dependency,
                            "DTS reference does not identify an XSD/XML document",
                        )

        if limit_exceeded or byte_limit_exceeded:
            reason = (
                "the taxonomy document limit was reached"
                if limit_exceeded
                else "the aggregate or per-document byte limit was reached"
            )
            for pending in (*schema_queue, *linkbase_queue):
                warn_unresolved(pending, reason)
            schema_queue.clear()
            linkbase_queue.clear()
        if limit_exceeded:
            warnings.append(
                "The taxonomy document limit was reached; DTS dependencies "
                "remain unresolved."
            )
        if byte_limit_exceeded:
            warnings.append(
                "The aggregate or per-document taxonomy byte limit was "
                "reached; remaining DTS dependencies were not retrieved."
            )

        schema_indexes: dict[str, dict[str, str]] = {}
        parsed_schemas: list[TaxonomySchema] = []
        for source_url, schema_raw in schema_raws.items():
            try:
                schema = parse_taxonomy_schema(
                    schema_raw,
                    source_url=source_url,
                    schemas=schema_indexes,
                )
            except ValueError as exc:
                warnings.append(
                    f"Could not parse taxonomy schema {source_url}: {exc}"
                )
                continue
            schema_indexes[source_url] = dict(schema.fragment_map)
            parsed_schemas.append(schema)

        # Reparse embedded linkbases with the complete DTS concept index.
        embedded_relationships: list[TaxonomyRelationship] = []
        embedded_labels: list[TaxonomyLabel] = []
        for source_url, schema_raw in schema_raws.items():
            try:
                schema = parse_taxonomy_schema(
                    schema_raw,
                    source_url=source_url,
                    schemas=schema_indexes,
                )
            except ValueError:
                continue
            embedded_relationships.extend(schema.embedded_relationships)
            embedded_labels.extend(schema.embedded_labels)

        relationships = list(embedded_relationships)
        labels = list(embedded_labels)
        for source_url, linkbase_raw in linkbase_raws.items():
            try:
                link_relationships, link_labels = parse_taxonomy_linkbase(
                    linkbase_raw,
                    source_url=source_url,
                    schemas=schema_indexes,
                )
            except ValueError as exc:
                warn_unresolved(
                    TaxonomyDtsReference(
                        "linkbase_parse_error", source_url, source_url
                    ),
                    str(exc),
                )
                continue
            relationships.extend(link_relationships)
            labels.extend(link_labels)

        concepts = tuple(
            concept for schema in parsed_schemas for concept in schema.concepts
        )
        role_definitions = tuple(
            item
            for schema in parsed_schemas
            for item in schema.role_definitions
        )
        arcrole_definitions = tuple(
            item
            for schema in parsed_schemas
            for item in schema.arcrole_definitions
        )
        references: list[TaxonomyReference] = []
        for source_url, schema_raw in schema_raws.items():
            try:
                references.extend(
                    parse_taxonomy_reference_linkbase(
                        schema_raw,
                        source_url=source_url,
                        schemas=schema_indexes,
                    )
                )
            except ValueError as exc:
                warnings.append(
                    f"Could not parse embedded reference resources from "
                    f"{source_url}: {exc}"
                )
        for source_url, linkbase_raw in linkbase_raws.items():
            try:
                references.extend(
                    parse_taxonomy_reference_linkbase(
                        linkbase_raw,
                        source_url=source_url,
                        schemas=schema_indexes,
                    )
                )
            except ValueError as exc:
                warnings.append(
                    f"Could not parse reference linkbase {source_url}: {exc}"
                )
        relationship_networks = build_taxonomy_relationship_networks(
            tuple(relationships)
        )
        dimensional_sets = build_dimensional_relationship_sets(
            tuple(relationships), concepts
        )
        if not entry_urls:
            warnings.append(
                "No entry-point taxonomy schema was successfully resolved."
            )
        if not relationships and not labels:
            warnings.append(
                "No presentation, calculation, definition or label "
                "relationships were extracted from the resolved DTS."
            )
        data = TaxonomyData(
            schema_urls=tuple(schema_raws),
            concepts=concepts,
            relationships=tuple(relationships),
            labels=tuple(labels),
            warnings=tuple(warnings),
            entry_schema_urls=tuple(entry_urls),
            linkbase_urls=tuple(linkbase_raws),
            unresolved_references=tuple(unresolved),
            dimensional_relationship_sets=dimensional_sets,
            role_definitions=role_definitions,
            arcrole_definitions=arcrole_definitions,
            references=tuple(references),
            relationship_networks=relationship_networks,
        )
        return SecFilingTaxonomy(
            filing=filing,
            data=data,
            source=primary_source,
            taxonomy_sources=tuple(taxonomy_sources),
        )

    async def resolve_ticker(self, ticker: str) -> SecIssuer:
        if self._tickers is None:
            payload, _ = await self.get_json(SEC_TICKERS_URL)
            self._tickers = parse_ticker_mapping(payload)
        try:
            return self._tickers[ticker.strip().upper()]
        except KeyError as exc:
            raise LookupError(f"SEC ticker not found: {ticker}") from exc

    async def get_filings(
        self,
        ticker_or_cik: str,
        *,
        forms: tuple[str, ...] = ("10-K", "10-Q", "10-K/A", "10-Q/A"),
        start_date: date | None = None,
        end_date: date | None = None,
    ) -> tuple[SecIssuer, tuple[SecFiling, ...], tuple[SecSource, ...]]:
        """Resolve an issuer and retrieve filing metadata without facts."""
        token = ticker_or_cik.strip()
        if _CIK_RE.fullmatch(token):
            cik = token.zfill(10)
            issuer = SecIssuer(cik=cik, name=f"CIK {cik}")
        else:
            issuer = await self.resolve_ticker(token)
            cik = issuer.cik
        submissions, submissions_source = await self.get_json(
            SEC_SUBMISSIONS_URL.format(cik=cik)
        )
        submission_sources = [submissions_source]
        issuer = enrich_issuer_from_submissions(issuer, submissions)
        filing_rows = list(parse_submissions(cik, submissions))
        # Older filing rows live in separate SEC JSON shards. Fetch only
        # shards whose advertised date range overlaps the requested window.
        if start_date is not None or end_date is not None:
            filing_index = submissions.get("filings", {})
            recent_rows = (
                filing_index.get("recent", {})
                if isinstance(filing_index, dict)
                else {}
            )
            recent_dates = (
                [
                    parsed
                    for raw in recent_rows.get("filingDate", [])
                    if (parsed := _parse_date(raw)) is not None
                ]
                if isinstance(recent_rows, dict)
                else []
            )
            needs_history = (
                not recent_dates
                or (start_date is not None and start_date < min(recent_dates))
                or (end_date is not None and end_date < min(recent_dates))
            )
            if needs_history:
                shard_files = (
                    filing_index.get("files", [])
                    if isinstance(filing_index, dict)
                    else []
                )
                for shard in shard_files:
                    if not isinstance(shard, dict):
                        continue
                    name = shard.get("name")
                    shard_from = _parse_date(shard.get("filingFrom"))
                    shard_to = _parse_date(shard.get("filingTo"))
                    if not isinstance(name, str) or "/" in name or "\\" in name:
                        continue
                    if shard_from and end_date and shard_from > end_date:
                        continue
                    if shard_to and start_date and shard_to < start_date:
                        continue
                    shard_payload, shard_source = await self.get_json(
                        SEC_SUBMISSIONS_FILE_URL.format(name=name)
                    )
                    filing_rows.extend(parse_submissions(cik, shard_payload))
                    submission_sources.append(shard_source)
        filings = filter_sec_filings(
            tuple(filing_rows),
            forms=forms,
            start_date=start_date,
            end_date=end_date,
        )
        return issuer, filings, tuple(submission_sources)

    async def collect(
        self,
        ticker_or_cik: str,
        *,
        forms: tuple[str, ...] = ("10-K", "10-Q", "10-K/A", "10-Q/A"),
        start_date: date | None = None,
        end_date: date | None = None,
    ) -> SecFinancials:
        """Collect filing metadata and standard Company Facts for one issuer."""
        issuer, filings, submission_sources = await self.get_filings(
            ticker_or_cik,
            forms=forms,
            start_date=start_date,
            end_date=end_date,
        )
        cik = issuer.cik
        facts_payload, facts_source = await self.get_json(
            SEC_FACTS_URL.format(cik=cik)
        )
        facts = parse_company_facts(cik, facts_payload)
        accessions = {f.accession_number for f in filings}
        facts = tuple(
            fact for fact in facts if fact.accession_number in accessions
        )
        fact_candidate_sets = compare_sec_fact_candidates(facts)
        normalized = normalize_sec_facts(facts)
        warnings = []
        conflicts = [
            item for item in fact_candidate_sets if item.status == "conflict"
        ]
        if conflicts:
            warnings.append(
                f"{len(conflicts)} canonical SEC fact context(s) contain "
                "conflicting candidate values and were excluded from "
                "normalized metrics pending review."
            )
        if not filings:
            warnings.append(
                "No filings matched the requested forms/date range."
            )
        if not facts:
            warnings.append(
                "No Company Facts observations matched the selected filings."
            )
        if not normalized:
            warnings.append(
                "No supported standard US-GAAP tags were normalized."
            )
        return SecFinancials(
            issuer,
            filings,
            facts,
            normalized,
            tuple([*submission_sources, facts_source]),
            tuple(warnings),
            fact_candidate_sets,
        )
