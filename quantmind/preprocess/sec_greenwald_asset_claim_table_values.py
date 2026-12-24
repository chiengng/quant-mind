"""Source-aware numeric cell candidates from asset and claims footnote tables."""

from __future__ import annotations

import re
from dataclasses import dataclass
from decimal import Decimal

from quantmind.preprocess.sec_filing_tables import (
    SecFilingFootnoteEvidence,
    SecFilingTableCell,
    SecFilingTableRow,
)
from quantmind.preprocess.sec_greenwald_asset_claim_tables import (
    SecGreenwaldAssetClaimTableCandidate,
    SecGreenwaldAssetClaimTableReview,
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
    ("millions", re.compile(r"\bmillions?\b", re.I)),
    ("thousands", re.compile(r"\bin\s+thousands?\b", re.I)),
    ("percent", re.compile(r"%|\bpercent(?:age)?\b", re.I)),
)


@dataclass(frozen=True, slots=True)
class SecGreenwaldAssetClaimTableValueCandidate:
    """One raw cell offered for asset or liability review."""

    table_candidate: SecGreenwaldAssetClaimTableCandidate
    row: SecFilingTableRow
    cell: SecFilingTableCell
    row_label: str
    column_index: int
    header_context: tuple[str, ...]
    table_context: tuple[str, ...]
    referenced_footnotes: tuple[SecFilingFootnoteEvidence, ...]
    unresolved_footnote_references: tuple[str, ...]
    raw_value: str
    parsed_value: Decimal | None
    period_signals: tuple[str, ...]
    unit_signals: tuple[str, ...]
    warnings: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class SecGreenwaldAssetClaimTableValueReview:
    """Unaggregated asset/claims table cell candidates."""

    candidates: tuple[SecGreenwaldAssetClaimTableValueCandidate, ...]
    table_count: int
    row_count: int
    warnings: tuple[str, ...]


def _parse_decimal(value: str) -> Decimal | None:
    match = _NUMBER.fullmatch(value)
    if match is None or bool(match.group("open")) != bool(match.group("close")):
        return None
    if match.group("open") and match.group("sign"):
        return None
    number = Decimal(match.group("number").replace(",", ""))
    return -number if match.group("open") or match.group("sign") else number


def _header_rows(
    table: SecGreenwaldAssetClaimTableCandidate,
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


def _unit_signals(text: str) -> tuple[str, ...]:
    return tuple(
        name for name, pattern in _UNIT_PATTERNS if pattern.search(text)
    )


def extract_sec_greenwald_asset_claim_table_values(
    review: SecGreenwaldAssetClaimTableReview,
) -> SecGreenwaldAssetClaimTableValueReview:
    """Retain every non-label cell; parse only standalone numeric tokens."""
    candidates: list[SecGreenwaldAssetClaimTableValueCandidate] = []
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
            row_label = nonempty[0].text
            for cell in nonempty[1:]:
                column_index = (
                    cell.column_start
                    if cell.column_start is not None
                    else cell.cell_index
                )
                header_context = _header_context(
                    headers, column_index, cell.column_span
                )
                table_context = tuple(
                    value
                    for value in (table.caption, table.summary)
                    if value and value.strip()
                )
                context_text = " ".join((*table_context, *header_context))
                parsed = _parse_decimal(cell.text)
                period_signals = tuple(
                    dict.fromkeys(_PERIOD.findall(context_text))
                )
                unit_signals = _unit_signals(f"{context_text} {cell.text}")
                local_warnings: list[str] = []
                if not period_signals:
                    local_warnings.append(
                        "No explicit period label was detected in the table caption, summary or column header."
                    )
                if not unit_signals:
                    local_warnings.append(
                        "No explicit unit signal was detected in the table caption, summary, column header or cell; raw cell text is retained."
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
                        "Cell text is not a standalone numeric token; raw text and "
                        "footnote references remain available."
                    )
                if table.truncated or cell.text_truncated:
                    local_warnings.append(
                        "The source table or cell was truncated; inspect the original filing."
                    )
                candidates.append(
                    SecGreenwaldAssetClaimTableValueCandidate(
                        table_candidate=table_candidate,
                        row=row,
                        cell=cell,
                        row_label=row_label,
                        column_index=column_index,
                        header_context=header_context,
                        table_context=table_context,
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
                        period_signals=period_signals,
                        unit_signals=unit_signals,
                        warnings=tuple(local_warnings),
                    )
                )

    if not review.candidates:
        warnings.append(
            "No asset/claims table candidates were supplied; cell-level coverage "
            "is unknown, not evidence that values are absent."
        )
    elif not candidates:
        warnings.append(
            "Asset/claims tables produced no cell candidates; inspect extraction "
            "coverage before drawing conclusions."
        )
    return SecGreenwaldAssetClaimTableValueReview(
        candidates=tuple(candidates),
        table_count=len(review.candidates),
        row_count=row_count,
        warnings=tuple(dict.fromkeys(warnings)),
    )


__all__ = [
    "SecGreenwaldAssetClaimTableValueCandidate",
    "SecGreenwaldAssetClaimTableValueReview",
    "extract_sec_greenwald_asset_claim_table_values",
]
