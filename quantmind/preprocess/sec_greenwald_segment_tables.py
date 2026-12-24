"""Conservative discovery of segment/business-mix tables in SEC filings.

The index emits table-level review leads from filing tables already extracted
by the source-preserving SEC table indexer. It does not parse financial values,
infer reportable segments, or aggregate rows.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Literal

from quantmind.preprocess.sec_filing_tables import (
    SecFilingFootnoteEvidence,
    SecFilingTableEvidence,
    SecFilingTableIndex,
)

SegmentBusinessMixDimension = Literal[
    "business_segment",
    "geography",
    "product_or_service",
    "major_customer",
]


@dataclass(frozen=True, slots=True)
class SecGreenwaldSegmentTableCandidate:
    """One source-preserving table offered for manual business-mix review."""

    table: SecFilingTableEvidence
    dimensions: tuple[SegmentBusinessMixDimension, ...]
    matched_signals: tuple[str, ...]
    warnings: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class SecGreenwaldSegmentTableReview:
    """Table-level segment/business-mix leads and coverage diagnostics."""

    candidates: tuple[SecGreenwaldSegmentTableCandidate, ...]
    table_count: int
    warnings: tuple[str, ...]
    footnotes: tuple[SecFilingFootnoteEvidence, ...] = ()


_DIMENSION_PATTERNS: tuple[
    tuple[SegmentBusinessMixDimension, re.Pattern[str]],
    ...,
] = (
    (
        "business_segment",
        re.compile(
            r"\b(?:operating\s+)?segments?\b|\bbusiness\s+units?\b", re.I
        ),
    ),
    (
        "geography",
        re.compile(
            r"\bgeograph(?:y|ic|ical)\b|\bcountr(?:y|ies)\b|\bregions?\b", re.I
        ),
    ),
    (
        "product_or_service",
        re.compile(
            r"\bproducts?\b|\bservices?\b|\bbrands?\b|\bproduct\s+lines?\b",
            re.I,
        ),
    ),
    (
        "major_customer",
        re.compile(
            r"\bmajor\s+customers?\b|\bsignificant\s+customers?\b", re.I
        ),
    ),
)


def _table_text(table: SecFilingTableEvidence) -> str:
    """Build a bounded text view for discovery while retaining the source table."""
    parts = [table.caption or "", table.summary or ""]
    for row in table.rows:
        parts.extend(cell.text for cell in row.cells)
    return " ".join(parts)


def discover_sec_greenwald_segment_tables(
    table_index: SecFilingTableIndex,
) -> SecGreenwaldSegmentTableReview:
    """Find likely segment/business-mix tables without interpreting their data.

    Matching is deliberately limited to table captions, summaries and cell
    text. Every candidate retains the complete original table, including its
    filing accession, report period, unit labels, row/cell order, source
    locators, footnote references and source response provenance.
    """
    candidates: list[SecGreenwaldSegmentTableCandidate] = []
    warnings = list(table_index.warnings)

    for table in table_index.tables:
        text = _table_text(table)
        dimensions: tuple[SegmentBusinessMixDimension, ...] = tuple(
            dimension
            for dimension, pattern in _DIMENSION_PATTERNS
            if pattern.search(text)
        )
        if not dimensions:
            continue
        local_warnings = [
            "Keyword matches identify a table for review only; they do not "
            "establish a reportable segment or business-mix disclosure."
        ]
        if table.truncated:
            local_warnings.append(
                "The source table was truncated by extraction bounds; inspect "
                "the original filing before drawing conclusions."
            )
        candidates.append(
            SecGreenwaldSegmentTableCandidate(
                table=table,
                dimensions=dimensions,
                matched_signals=dimensions,
                warnings=tuple(local_warnings),
            )
        )

    if not table_index.tables:
        warnings.append(
            "No filing tables were supplied; segment-table coverage is unknown, "
            "not evidence that segment disclosures are absent."
        )
    elif not candidates:
        warnings.append(
            "No table matched the conservative segment/business-mix discovery "
            "terms; coverage remains unknown, not evidence of absence."
        )
    return SecGreenwaldSegmentTableReview(
        candidates=tuple(candidates),
        table_count=len(table_index.tables),
        warnings=tuple(dict.fromkeys(warnings)),
        footnotes=tuple(
            footnote
            for footnote in table_index.footnotes
            if footnote.accession_number
            in {candidate.table.accession_number for candidate in candidates}
        ),
    )


__all__ = [
    "SegmentBusinessMixDimension",
    "SecGreenwaldSegmentTableCandidate",
    "SecGreenwaldSegmentTableReview",
    "discover_sec_greenwald_segment_tables",
]
