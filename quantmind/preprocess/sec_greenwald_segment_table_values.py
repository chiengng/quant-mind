"""Source-aware value candidates from segment/business-mix filing tables.

The extractor retains row/cell objects and reports only unambiguous raw numeric
tokens. It does not convert units, infer missing periods, aggregate segment
values, or select authoritative observations.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from decimal import Decimal

from quantmind.preprocess.sec_filing_tables import (
    SecFilingFootnoteEvidence,
    SecFilingTableCell,
    SecFilingTableRow,
)
from quantmind.preprocess.sec_greenwald_segment_tables import (
    SecGreenwaldSegmentTableCandidate,
    SecGreenwaldSegmentTableReview,
)

_NUMBER = re.compile(
    r"^\s*(?P<open>\()?\s*(?P<currency>[$€£])?\s*(?P<sign>-)?"
    r"(?P<number>(?:\d+|\d{1,3}(?:,\d{3})+)(?:\.\d+)?)"
    r"\s*(?P<percent>%)?\s*(?P<close>\))?\s*$"
)
_PERIOD = re.compile(r"\b(?:Q[1-4]\s*)?(?:FY\s*)?(?:19|20)\d{2}\b", re.I)
_UNIT_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("USD", re.compile(r"\bUSD\b|\$", re.I)),
    ("EUR", re.compile(r"\bEUR\b|€", re.I)),
    ("GBP", re.compile(r"\bGBP\b|£", re.I)),
    ("millions", re.compile(r"\bin\s+millions?\b", re.I)),
    ("thousands", re.compile(r"\bin\s+thousands?\b", re.I)),
    ("shares", re.compile(r"\bshares?\b", re.I)),
    ("percent", re.compile(r"%|\bpercent(?:age)?\b", re.I)),
)
_MEASURE_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("revenue", re.compile(r"\b(?:revenue|revenues|sales|net sales)\b", re.I)),
    ("operating_income", re.compile(r"\boperating income\b", re.I)),
    ("assets", re.compile(r"\btotal assets\b|\bassets\b", re.I)),
    (
        "depreciation_amortization",
        re.compile(r"\bdepreciation\b|\bamortization\b", re.I),
    ),
    (
        "capital_expenditures",
        re.compile(r"\bcapital expenditures?\b|\bcapex\b", re.I),
    ),
)


@dataclass(frozen=True, slots=True)
class SecGreenwaldSegmentTableValueCandidate:
    """One original table cell retained as a potential numeric measure."""

    table_candidate: SecGreenwaldSegmentTableCandidate
    row: SecFilingTableRow
    cell: SecFilingTableCell
    row_label: str
    column_index: int
    header_context: tuple[str, ...]
    referenced_footnotes: tuple[SecFilingFootnoteEvidence, ...]
    unresolved_footnote_references: tuple[str, ...]
    raw_value: str
    parsed_value: Decimal | None
    measure_signals: tuple[str, ...]
    period_signals: tuple[str, ...]
    unit_signals: tuple[str, ...]
    warnings: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class SecGreenwaldSegmentTableValueReview:
    """Unaggregated table-cell candidates with source and coverage warnings."""

    candidates: tuple[SecGreenwaldSegmentTableValueCandidate, ...]
    table_count: int
    row_count: int
    warnings: tuple[str, ...]


def _parse_decimal(value: str) -> Decimal | None:
    """Parse only a standalone numeric token; never strip footnotes or prose."""
    match = _NUMBER.fullmatch(value)
    if match is None:
        return None
    if bool(match.group("open")) != bool(match.group("close")):
        return None
    if match.group("open") and match.group("sign"):
        return None
    number = Decimal(match.group("number").replace(",", ""))
    if match.group("open") or match.group("sign"):
        number = -number
    return number


def _header_rows(
    table: SecGreenwaldSegmentTableCandidate,
) -> tuple[SecFilingTableRow, ...]:
    return tuple(
        row
        for row in table.table.rows
        if (nonempty := tuple(cell for cell in row.cells if cell.text.strip()))
        and all(cell.cell_type == "header" for cell in nonempty)
    )


def _header_context(
    rows: tuple[SecFilingTableRow, ...],
    column_start: int,
    column_span: int = 1,
) -> tuple[str, ...]:
    column_end = column_start + column_span
    return tuple(
        cell.text
        for row in rows
        for cell in row.cells
        if (
            (
                cell.column_start
                if cell.column_start is not None
                else cell.cell_index
            )
            < column_end
            and column_start
            < (
                (
                    cell.column_start
                    if cell.column_start is not None
                    else cell.cell_index
                )
                + cell.column_span
            )
            and cell.text.strip()
        )
    )


def _signals(
    patterns: tuple[tuple[str, re.Pattern[str]], ...], text: str
) -> tuple[str, ...]:
    return tuple(name for name, pattern in patterns if pattern.search(text))


def extract_sec_greenwald_segment_table_values(
    review: SecGreenwaldSegmentTableReview,
) -> SecGreenwaldSegmentTableValueReview:
    """Create raw cell candidates from previously discovered segment tables.

    The first non-empty cell in each non-header row is retained as its row
    label. Every later non-empty cell is a candidate, even when it cannot be
    parsed numerically. Header text is attached by original column index;
    units and periods are signals only and are never applied or inferred.
    """
    candidates: list[SecGreenwaldSegmentTableValueCandidate] = []
    warnings = list(review.warnings)
    row_count = 0

    for table_candidate in review.candidates:
        table = table_candidate.table
        headers = _header_rows(table_candidate)
        data_rows = tuple(row for row in table.rows if row not in headers)
        row_count += len(data_rows)
        for row in data_rows:
            nonempty = tuple(cell for cell in row.cells if cell.text.strip())
            if len(nonempty) < 2:
                continue
            row_label_cell = nonempty[0]
            row_label = row_label_cell.text
            for cell in nonempty[1:]:
                column_index = (
                    cell.column_start
                    if cell.column_start is not None
                    else cell.cell_index
                )
                header_context = _header_context(
                    headers, column_index, cell.column_span
                )
                context_text = " ".join(header_context)
                parsed = _parse_decimal(cell.text)
                local_warnings: list[str] = []
                measure_signals = _signals(_MEASURE_PATTERNS, context_text)
                period_signals = tuple(
                    dict.fromkeys(_PERIOD.findall(context_text))
                )
                unit_signals = _signals(
                    _UNIT_PATTERNS, f"{context_text} {cell.text}"
                )
                if not period_signals:
                    local_warnings.append(
                        "No explicit period label was detected in this column header; "
                        "the filing report date is retained only as table metadata."
                    )
                if not unit_signals:
                    local_warnings.append(
                        "No explicit unit signal was detected in this column header; "
                        "the raw cell text is retained without unit inference."
                    )
                if not measure_signals:
                    local_warnings.append(
                        "No recognized measure label was detected in this column header."
                    )
                resolved_ids = {
                    footnote.footnote_id
                    for footnote in review.footnotes
                    if footnote.accession_number == table.accession_number
                }
                unresolved_references = tuple(
                    reference
                    for reference in cell.references
                    if reference not in resolved_ids
                )
                if unresolved_references:
                    local_warnings.append(
                        "One or more cell footnote references could not be resolved "
                        "to a definition in this filing accession; inspect the original filing."
                    )
                if parsed is None:
                    local_warnings.append(
                        "Cell text is not a standalone unambiguous numeric token; "
                        "raw text and footnote references remain available."
                    )
                if table.truncated or cell.text_truncated:
                    local_warnings.append(
                        "The source table or cell was truncated; inspect the original filing."
                    )
                candidates.append(
                    SecGreenwaldSegmentTableValueCandidate(
                        table_candidate=table_candidate,
                        row=row,
                        cell=cell,
                        row_label=row_label,
                        column_index=column_index,
                        header_context=header_context,
                        referenced_footnotes=tuple(
                            footnote
                            for reference in cell.references
                            for footnote in review.footnotes
                            if footnote.accession_number
                            == table.accession_number
                            and footnote.footnote_id == reference
                        ),
                        unresolved_footnote_references=unresolved_references,
                        raw_value=cell.text,
                        parsed_value=parsed,
                        measure_signals=measure_signals,
                        period_signals=period_signals,
                        unit_signals=unit_signals,
                        warnings=tuple(local_warnings),
                    )
                )

    if not review.candidates:
        warnings.append(
            "No segment/business-mix table candidates were supplied; table-value "
            "coverage is unknown, not evidence that values are absent."
        )
    elif not candidates:
        warnings.append(
            "Discovered tables produced no row-level value candidates; inspect "
            "table structure and extraction coverage before drawing conclusions."
        )
    return SecGreenwaldSegmentTableValueReview(
        candidates=tuple(candidates),
        table_count=len(review.candidates),
        row_count=row_count,
        warnings=tuple(dict.fromkeys(warnings)),
    )


__all__ = [
    "SecGreenwaldSegmentTableValueCandidate",
    "SecGreenwaldSegmentTableValueReview",
    "extract_sec_greenwald_segment_table_values",
]
