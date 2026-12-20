"""Research-oriented indexing of SEC statement and note evidence.

The index joins the SEC's as-filed NUM and TXT observations to submission,
tag-definition and dimension metadata. It preserves lexical source values and
adds only broad, searchable topic hints; it does not interpret accounting data.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Literal

from quantmind.preprocess.sec_financial_statement_notes import (
    SecDatasetRow,
    SecFinancialStatementNotesCollection,
    SecFinancialStatementNotesDataset,
)
from quantmind.preprocess.sec_edgar import SecSource

ResearchTopic = Literal[
    "asset_base",
    "liabilities_and_claims",
    "earnings_and_normalization",
    "cash_generation_and_reinvestment",
    "franchise_and_growth_evidence",
    "management_and_ownership",
    "risk_and_commitments",
]

_TOPIC_TERMS: tuple[tuple[ResearchTopic, tuple[str, ...]], ...] = (
    (
        "asset_base",
        (
            "cashandcashequivalents",
            "receivable",
            "inventory",
            "inventories",
            "propertyplantandequipment",
            "goodwill",
            "intangible",
            "rightofuseasset",
            "investment",
            "deferredtaxasset",
            "pensionasset",
            "asset",
        ),
    ),
    (
        "liabilities_and_claims",
        (
            "liabilit",
            "debt",
            "payable",
            "pension",
            "lease",
            "commitment",
            "contingenc",
            "obligation",
            "guarantee",
            "accrued",
        ),
    ),
    (
        "earnings_and_normalization",
        (
            "revenue",
            "sales",
            "operatingincome",
            "costof",
            "expense",
            "profit",
            "loss",
            "impairment",
            "restructur",
            "depreciation",
            "amortization",
            "incometax",
            "gainloss",
            "sharebasedcompensation",
            "stockbasedcompensation",
        ),
    ),
    (
        "cash_generation_and_reinvestment",
        (
            "cashflow",
            "paymentstoacquire",
            "capitalexpenditure",
            "propertyplantandequipment",
            "researchanddevelopment",
            "software",
            "acquisition",
            "businesscombination",
            "dividend",
            "repurchase",
            "capitalized",
        ),
    ),
    (
        "franchise_and_growth_evidence",
        (
            "segment",
            "geographic",
            "customer",
            "backlog",
            "remainingperformanceobligation",
            "contractliabilit",
            "contractasset",
            "product",
            "service",
            "researchanddevelopment",
            "marketing",
        ),
    ),
    (
        "management_and_ownership",
        (
            "stockbasedcompensation",
            "sharebasedcompensation",
            "option",
            "beneficialownership",
            "relatedparty",
            "director",
            "executive",
            "pension",
        ),
    ),
    (
        "risk_and_commitments",
        (
            "litigation",
            "environmental",
            "insurance",
            "pension",
            "concentration",
            "guarantee",
            "commitment",
            "contingenc",
            "covenant",
            "derivative",
        ),
    ),
)


@dataclass(frozen=True, slots=True)
class SecResearchInput:
    """One source-faithful numeric fact or tagged text disclosure."""

    accession_number: str
    issuer_cik: str
    issuer_name: str
    form: str
    filing_date: str
    report_period: str
    fiscal_year: str
    fiscal_period: str
    table_name: Literal["num", "txt"]
    source_row_number: int
    tag: str
    taxonomy_version: str
    concept_label: str
    concept_description: str
    custom_taxonomy: bool | None
    raw_value: str
    unit: str
    period_end: str
    period_quarters: str
    dimension_hash: str
    dimension_segments: str
    record_priority: str
    topics: tuple[ResearchTopic, ...]
    matched_terms: tuple[str, ...]
    source_url: str
    source_sha256: str


@dataclass(frozen=True, slots=True)
class SecResearchInputIndex:
    """Query-friendly issuer evidence joined from one or more SEC archives."""

    issuer_cik: str
    issuer_name: str
    facts: tuple[SecResearchInput, ...]
    warnings: tuple[str, ...]

    @property
    def topic_counts(self) -> tuple[tuple[ResearchTopic, int], ...]:
        """Count evidence records tagged with each broad research topic."""
        return tuple(
            (
                topic,
                sum(topic in item.topics for item in self.facts),
            )
            for topic, _ in _TOPIC_TERMS
        )

    @property
    def unclassified_count(self) -> int:
        """Count source records for which no topic keyword matched."""
        return sum(not item.topics for item in self.facts)


def _normalize_search_text(value: str) -> str:
    """Remove punctuation and whitespace for conservative token matching."""
    return re.sub(r"[^a-z0-9]", "", value.casefold())


def _classify_concept(
    tag: str, label: str, description: str
) -> tuple[tuple[ResearchTopic, ...], tuple[str, ...]]:
    """Return broad discovery topics and the exact matched keyword fragments.

    Topics are search hints, not accounting classifications. Unmatched records
    are retained with an empty topic tuple.
    """
    search_text = _normalize_search_text(" ".join((tag, label, description)))
    topics: list[ResearchTopic] = []
    matched_terms: list[str] = []
    for topic, terms in _TOPIC_TERMS:
        matches = tuple(term for term in terms if term in search_text)
        if matches:
            topics.append(topic)
            matched_terms.extend(matches)
    return tuple(topics), tuple(dict.fromkeys(matched_terms))


def _row_value(row: SecDatasetRow, name: str) -> str:
    """Return a source field as a string, using an empty string if absent."""
    return row.get(name) or ""


def _custom_flag(value: str) -> bool | None:
    """Parse only the SEC data-set's explicit zero/one custom flag."""
    if value == "1":
        return True
    if value == "0":
        return False
    return None


def _index_dataset(
    dataset: SecFinancialStatementNotesDataset,
) -> tuple[tuple[SecResearchInput, ...], tuple[str, ...]]:
    """Join numeric and text evidence to SUB, TAG, DIM and source metadata."""
    warnings = list(dataset.warnings)
    for table in dataset.tables:
        if table.truncated:
            warnings.append(
                f"{table.name.upper()} was truncated before research indexing."
            )

    submissions = dataset.table("sub")
    if submissions is None:
        return (), tuple((*warnings, "Dataset has no SUB table."))
    submission_by_accession = {
        _row_value(row, "adsh"): row
        for row in submissions.rows
        if _row_value(row, "adsh")
    }

    tags_table = dataset.table("tag")
    tag_by_key = (
        {
            (_row_value(row, "tag"), _row_value(row, "version")): row
            for row in tags_table.rows
        }
        if tags_table is not None
        else {}
    )
    dimensions_table = dataset.table("dim")
    dimension_by_hash = (
        {
            _row_value(row, "dimh"): _row_value(row, "segments")
            for row in dimensions_table.rows
            if _row_value(row, "dimh")
        }
        if dimensions_table is not None
        else {}
    )

    facts: list[SecResearchInput] = []
    for table_name in ("num", "txt"):
        table = dataset.table(table_name)
        if table is None:
            continue
        for row_number, row in enumerate(table.rows, start=1):
            accession = _row_value(row, "adsh")
            submission = submission_by_accession.get(accession)
            if submission is None:
                warnings.append(
                    f"{table_name.upper()} row {row_number} has no matching "
                    "SUB submission and was not indexed."
                )
                continue

            tag = _row_value(row, "tag")
            version = _row_value(row, "version")
            definition = tag_by_key.get((tag, version))
            label = (
                _row_value(definition, "tlabel")
                if definition is not None
                else tag
            )
            description = (
                _row_value(definition, "doc") if definition is not None else ""
            )
            topics, matched_terms = _classify_concept(
                tag, label, description
            )
            dimension_hash = _row_value(row, "dimh")
            facts.append(
                SecResearchInput(
                    accession_number=accession,
                    issuer_cik=_row_value(submission, "cik"),
                    issuer_name=_row_value(submission, "name"),
                    form=_row_value(submission, "form"),
                    filing_date=_row_value(submission, "filed"),
                    report_period=_row_value(submission, "period"),
                    fiscal_year=_row_value(submission, "fy"),
                    fiscal_period=_row_value(submission, "fp"),
                    table_name=table_name,
                    source_row_number=row_number,
                    tag=tag,
                    taxonomy_version=version,
                    concept_label=label,
                    concept_description=description,
                    custom_taxonomy=(
                        _custom_flag(_row_value(definition, "custom"))
                        if definition is not None
                        else None
                    ),
                    raw_value=_row_value(row, "value"),
                    unit=_row_value(row, "uom"),
                    period_end=_row_value(row, "ddate"),
                    period_quarters=_row_value(row, "qtrs"),
                    dimension_hash=dimension_hash,
                    dimension_segments=dimension_by_hash.get(
                        dimension_hash, ""
                    ),
                    record_priority=_row_value(row, "iprx"),
                    topics=topics,
                    matched_terms=matched_terms,
                    source_url=dataset.source.url,
                    source_sha256=dataset.source.sha256,
                )
            )
    return tuple(facts), tuple(dict.fromkeys(warnings))


def index_sec_financial_statement_notes(
    collection: SecFinancialStatementNotesCollection,
) -> SecResearchInputIndex:
    """Join SEC notes data into searchable evidence records for Greenwald research.

    Every selected NUM and TXT row with a matching SUB accession is preserved.
    Values and dimensions remain source strings. Keyword topics help locate
    evidence for asset, earnings, reinvestment, franchise and risk research;
    they do not resolve whether a fact is economically relevant or correct.
    """
    facts: list[SecResearchInput] = []
    warnings = list(collection.warnings)
    for dataset in collection.datasets:
        dataset_facts, dataset_warnings = _index_dataset(dataset)
        facts.extend(dataset_facts)
        warnings.extend(dataset_warnings)
    return SecResearchInputIndex(
        issuer_cik=collection.issuer.cik,
        issuer_name=collection.issuer.name,
        facts=tuple(facts),
        warnings=tuple(dict.fromkeys(warnings)),
    )
