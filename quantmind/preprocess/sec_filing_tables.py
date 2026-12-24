"""Addressable SEC filing tables and footnote evidence.

The index operates on already-collected archive artifacts and narrative
sections. Original HTML bytes are preferred for element and source-line
locators; extracted Markdown tables remain available when raw bytes are absent.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import date
from typing import Literal, TypeAlias

import lxml.etree as etree
from lxml import html

from quantmind.preprocess.sec_edgar import (
    SecFilingArchiveArtifact,
    SecFilingArchiveCollection,
)
from quantmind.preprocess.sec_filing_narratives import (
    SecFilingNarrativeIndex,
    SecFilingNarrativeSection,
)

TableSourceFormat = Literal["html", "html_fragment", "markdown"]
TableSourceRecord: TypeAlias = (
    SecFilingArchiveArtifact | SecFilingNarrativeSection
)

_PIPE_SEPARATOR = re.compile(r"^:?-{3,}:?$")
_FOOTNOTE_DEFINITION = re.compile(r"^\s*\[\^([^\]]+)\]:\s*(.*)$")
_FOOTNOTE_MARKER = re.compile(
    r"(?:foot[\W_]*notes?|ftn\d*|fnref\d*)", re.IGNORECASE
)
_HTML_TABLE = re.compile(r"<\s*table\b", re.IGNORECASE)
_SPACE = re.compile(r"\s+")


@dataclass(frozen=True, slots=True)
class SecFilingTableCell:
    """One table cell with source-position and footnote-reference locators."""

    row_index: int
    cell_index: int
    cell_type: Literal["header", "data"]
    text: str
    element_id: str | None
    source_line: int | None
    references: tuple[str, ...]
    text_truncated: bool = False
    row_span: int = 1
    column_span: int = 1
    column_start: int | None = None


@dataclass(frozen=True, slots=True)
class SecFilingTableRow:
    """One row in the original table order."""

    row_index: int
    cells: tuple[SecFilingTableCell, ...]
    is_header: bool
    source_line: int | None


@dataclass(frozen=True, slots=True)
class SecFilingTableEvidence:
    """One extracted table, retaining its original filing/artifact locator."""

    table_id: str
    issuer_cik: str
    issuer_name: str
    accession_number: str
    form: str
    filing_date: str
    report_date: str | None
    filename: str
    source_format: TableSourceFormat
    table_order: int
    element_id: str | None
    source_line_start: int | None
    source_line_end: int | None
    section_id: str | None
    section_line_start: int | None
    section_line_end: int | None
    caption: str | None
    summary: str | None
    rows: tuple[SecFilingTableRow, ...]
    truncated: bool
    source_url: str | None
    source_sha256: str | None
    source_retrieved_at: str | None
    source_record: TableSourceRecord

    @property
    def row_count(self) -> int:
        """Return the number of retained rows."""
        return len(self.rows)

    @property
    def cell_count(self) -> int:
        """Return the number of retained cells."""
        return sum(len(row.cells) for row in self.rows)


@dataclass(frozen=True, slots=True)
class SecFilingFootnoteEvidence:
    """One footnote definition or explicitly marked HTML footnote element."""

    footnote_id: str
    issuer_cik: str
    issuer_name: str
    accession_number: str
    form: str
    filing_date: str
    report_date: str | None
    filename: str
    source_format: TableSourceFormat
    text: str
    element_id: str | None
    source_line_start: int | None
    source_line_end: int | None
    section_id: str | None
    section_line_start: int | None
    section_line_end: int | None
    source_url: str | None
    source_sha256: str | None
    source_retrieved_at: str | None
    source_record: TableSourceRecord
    warnings: tuple[str, ...] = ()


@dataclass(frozen=True, slots=True)
class SecFilingTableIndex:
    """Issuer-level index of filing tables, rows, cells and footnote definitions."""

    issuer_cik: str
    issuer_name: str
    tables: tuple[SecFilingTableEvidence, ...]
    footnotes: tuple[SecFilingFootnoteEvidence, ...]
    warnings: tuple[str, ...]

    @property
    def table_count(self) -> int:
        """Return the number of indexed tables."""
        return len(self.tables)

    @property
    def footnote_count(self) -> int:
        """Return the number of indexed footnote definitions."""
        return len(self.footnotes)

    def by_accession(
        self, accession_number: str
    ) -> tuple[SecFilingTableEvidence, ...]:
        """Return all tables for one filing accession."""
        return tuple(
            item
            for item in self.tables
            if item.accession_number == accession_number
        )

    def footnotes_by_accession(
        self, accession_number: str
    ) -> tuple[SecFilingFootnoteEvidence, ...]:
        """Return all footnote definitions for one filing accession."""
        return tuple(
            item
            for item in self.footnotes
            if item.accession_number == accession_number
        )


def _collapse(value: str) -> str:
    """Collapse layout whitespace while preserving the original token text."""
    return _SPACE.sub(" ", value).strip()


def _iso(value: date | str | None) -> str | None:
    """Render date values as ISO strings without deriving new dates."""
    return value.isoformat() if isinstance(value, date) else value


def _cik_key(value: str) -> str:
    digits = value.strip()
    if not digits.isdigit():
        raise ValueError(f"issuer CIK must contain only digits: {value!r}")
    return str(int(digits))


def _markdown_cells(line: str) -> tuple[str, ...]:
    """Split a pipe row while preserving escaped vertical bars."""
    value = line.strip()
    if value.startswith("|"):
        value = value[1:]
    if value.endswith("|"):
        value = value[:-1]
    return tuple(
        _collapse(cell.replace(r"\|", "|").strip())
        for cell in re.split(r"(?<!\\)\|", value)
    )


def _is_markdown_table_start(lines: list[str], index: int) -> bool:
    if index + 1 >= len(lines) or "|" not in lines[index]:
        return False
    separator = _markdown_cells(lines[index + 1])
    return bool(separator) and all(
        _PIPE_SEPARATOR.fullmatch(cell) for cell in separator
    )


def _source_values(
    record: TableSourceRecord,
) -> tuple[str | None, str | None, str | None]:
    if isinstance(record, SecFilingArchiveArtifact):
        source = record.source
        return (
            source.url if source else None,
            source.sha256 if source else None,
            source.retrieved_at if source else None,
        )
    return record.source_url, record.source_sha256, record.source_retrieved_at


def _metadata(
    record: TableSourceRecord,
) -> tuple[str, str, str, str, str, str | None, str]:
    if isinstance(record, SecFilingArchiveArtifact):
        filing = record.filing
        return (
            filing.accession_number,
            filing.cik,
            "",  # issuer name is supplied by the top-level collection
            filing.form,
            filing.filing_date.isoformat(),
            _iso(filing.report_date),
            record.filename,
        )
    return (
        record.accession_number,
        record.issuer_cik,
        record.issuer_name,
        record.form,
        record.filing_date.isoformat(),
        _iso(record.report_date),
        record.filename,
    )


def _positive_span(value: str | None) -> int:
    """Retain valid positive HTML cell spans; malformed values stay at one."""
    if value is None or not value.isdigit():
        return 1
    parsed = int(value)
    return parsed if parsed > 0 else 1


def _references_from_cell(cell: etree._Element) -> tuple[str, ...]:
    references: list[str] = []
    for link in cell.xpath(".//a[@href]"):
        href = str(link.get("href", "")).strip()
        if href.startswith("#"):
            references.append(href[1:])
    for name in ("headers", "aria-describedby"):
        value = cell.get(name)
        if value:
            references.extend(str(value).split())
    return tuple(dict.fromkeys(references))


def _html_footnotes(
    root: etree._Element,
    *,
    record: TableSourceRecord,
    source_format: TableSourceFormat,
    issuer_name: str,
    line_offset: int = 0,
    max_footnotes: int,
    referenced_ids: tuple[str, ...] = (),
) -> tuple[SecFilingFootnoteEvidence, ...]:
    if max_footnotes <= 0:
        return ()
    accession, cik, _, form, filed, report, filename = _metadata(record)
    source_url, source_sha, retrieved = _source_values(record)
    result: list[SecFilingFootnoteEvidence] = []
    elements = root.xpath("self::*[@id or @class] | .//*[@id or @class]")
    elements_by_id = {
        str(element.get("id")): element
        for element in elements
        if element.get("id")
    }
    for element in elements:
        element_id = str(element.get("id") or "")
        class_name = str(element.get("class") or "")
        marker = f"{element_id} {class_name}"
        tag = str(element.tag)
        normalized_tag = tag.casefold()
        is_inline_xbrl_footnote = normalized_tag == "ix:footnote" or (
            tag.startswith("{http://www.xbrl.org/2013/inlineXBRL}")
            and tag.rsplit("}", 1)[-1].casefold() == "footnote"
        )
        is_inline_xbrl_continuation = normalized_tag == "ix:continuation" or (
            tag.startswith("{http://www.xbrl.org/2013/inlineXBRL}")
            and tag.rsplit("}", 1)[-1].casefold() == "continuation"
        )
        if is_inline_xbrl_continuation:
            continue
        if (
            not is_inline_xbrl_footnote
            and not _FOOTNOTE_MARKER.search(marker)
            and element_id not in referenced_ids
        ):
            continue
        text_parts = [_collapse(" ".join(element.itertext()))]
        line_start = element.sourceline
        line_end = line_start
        continuation_id = element.get("continuedAt") or element.get(
            "continuedat"
        )
        seen_ids = {element_id} if element_id else set()
        local_warnings: list[str] = []
        while continuation_id:
            continuation_key = str(continuation_id)
            if continuation_key in seen_ids:
                local_warnings.append(
                    "Inline XBRL footnote continuation contains a cycle; "
                    "the extracted text may be incomplete."
                )
                break
            seen_ids.add(continuation_key)
            continuation = elements_by_id.get(continuation_key)
            if continuation is None:
                local_warnings.append(
                    f"Inline XBRL footnote continuation {continuation_key!r} "
                    "was not found in the same filing artifact; extracted "
                    "footnote text may be incomplete."
                )
                break
            continuation_text = _collapse(" ".join(continuation.itertext()))
            if continuation_text:
                text_parts.append(continuation_text)
            line_end = continuation.sourceline or line_end
            continuation_id = continuation.get(
                "continuedAt"
            ) or continuation.get("continuedat")
        text = " ".join(part for part in text_parts if part)
        if not text:
            continue
        footnote_id = element_id or f"footnote-line-{element.sourceline or 0}"
        result.append(
            SecFilingFootnoteEvidence(
                footnote_id=footnote_id,
                issuer_cik=cik,
                issuer_name=issuer_name,
                accession_number=accession,
                form=form,
                filing_date=filed,
                report_date=report,
                filename=filename,
                source_format=source_format,
                text=text,
                element_id=element_id or None,
                source_line_start=(line_start + line_offset)
                if line_start
                else None,
                source_line_end=(line_end + line_offset) if line_end else None,
                section_id=(
                    record.section_id
                    if isinstance(record, SecFilingNarrativeSection)
                    else None
                ),
                section_line_start=(
                    record.line_start
                    if isinstance(record, SecFilingNarrativeSection)
                    else None
                ),
                section_line_end=(
                    record.line_end
                    if isinstance(record, SecFilingNarrativeSection)
                    else None
                ),
                source_url=source_url,
                source_sha256=source_sha,
                source_retrieved_at=retrieved,
                source_record=record,
                warnings=tuple(local_warnings),
            )
        )
        if len(result) >= max_footnotes:
            break
    return tuple(result)


def _html_tables(
    source: bytes | str,
    *,
    record: TableSourceRecord,
    source_format: TableSourceFormat,
    issuer_name: str,
    table_offset: int,
    max_tables: int,
    max_rows_per_table: int,
    max_cells_per_row: int,
    max_cell_chars: int,
    line_offset: int = 0,
) -> tuple[tuple[SecFilingTableEvidence, ...], tuple[str, ...]]:
    parser = html.HTMLParser(recover=True, no_network=True)
    try:
        root = html.fromstring(source, parser=parser)
    except (etree.ParserError, ValueError) as error:
        return (), (f"Unable to parse HTML filing artifact: {error}",)

    accession, cik, _, form, filed, report, filename = _metadata(record)
    source_url, source_sha, retrieved = _source_values(record)
    tables: list[SecFilingTableEvidence] = []
    warnings: list[str] = []
    nodes = root.xpath("self::table | .//table")
    for table_number, table in enumerate(nodes, start=1):
        if len(tables) >= max_tables:
            warnings.append(
                f"Table limit {max_tables} reached for {accession} {filename}."
            )
            break
        caption_nodes = table.xpath("./caption")
        caption = (
            _collapse(" ".join(caption_nodes[0].itertext()))
            if caption_nodes
            else None
        )
        rows: list[SecFilingTableRow] = []
        row_nodes = []
        for row in table.xpath(".//tr"):
            ancestor = row.getparent()
            while ancestor is not None and str(ancestor.tag).lower() != "table":
                ancestor = ancestor.getparent()
            if ancestor is table:
                row_nodes.append(row)
        truncated = len(row_nodes) > max_rows_per_table
        occupied_columns: dict[int, int] = {}
        for row_index, row in enumerate(row_nodes[:max_rows_per_table]):
            cell_nodes = row.xpath("./th | ./td")
            if len(cell_nodes) > max_cells_per_row:
                truncated = True
                warnings.append(
                    f"Cell limit {max_cells_per_row} reached for "
                    f"{accession} {filename} table {table_number} row {row_index}."
                )
            cells = []
            column_cursor = 0
            for cell_index, cell in enumerate(cell_nodes[:max_cells_per_row]):
                row_span = _positive_span(cell.get("rowspan"))
                column_span = _positive_span(cell.get("colspan"))
                while any(
                    occupied_columns.get(column, -1) > row_index
                    for column in range(
                        column_cursor, column_cursor + column_span
                    )
                ):
                    column_cursor += 1
                column_start = column_cursor
                if row_span > 1:
                    for column in range(
                        column_start, column_start + column_span
                    ):
                        occupied_columns[column] = max(
                            occupied_columns.get(column, -1),
                            row_index + row_span,
                        )
                text = _collapse(" ".join(cell.itertext()))
                text_truncated = len(text) > max_cell_chars
                if text_truncated:
                    truncated = True
                    text = text[:max_cell_chars]
                tag = str(cell.tag).lower()
                line = cell.sourceline
                cells.append(
                    SecFilingTableCell(
                        row_index=row_index,
                        cell_index=cell_index,
                        cell_type="header" if tag == "th" else "data",
                        text=text,
                        element_id=str(cell.get("id"))
                        if cell.get("id")
                        else None,
                        source_line=(line + line_offset) if line else None,
                        references=_references_from_cell(cell),
                        text_truncated=text_truncated,
                        row_span=row_span,
                        column_span=column_span,
                        column_start=column_start,
                    )
                )
                column_cursor += column_span
            row_line = row.sourceline
            rows.append(
                SecFilingTableRow(
                    row_index=row_index,
                    cells=tuple(cells),
                    is_header=any(cell.cell_type == "header" for cell in cells),
                    source_line=(row_line + line_offset) if row_line else None,
                )
            )
        if truncated:
            warnings.append(
                f"Table {table_number} in {accession} {filename} was truncated "
                "by configured row/cell/text bounds."
            )
        line = table.sourceline
        section = (
            record if isinstance(record, SecFilingNarrativeSection) else None
        )
        tables.append(
            SecFilingTableEvidence(
                table_id=f"{accession}:{filename}:html-table-{table_offset + table_number:04d}",
                issuer_cik=cik,
                issuer_name=issuer_name,
                accession_number=accession,
                form=form,
                filing_date=filed,
                report_date=report,
                filename=filename,
                source_format=source_format,
                table_order=table_offset + table_number,
                element_id=str(table.get("id")) if table.get("id") else None,
                source_line_start=(line + line_offset) if line else None,
                source_line_end=None,
                section_id=section.section_id if section else None,
                section_line_start=section.line_start if section else None,
                section_line_end=section.line_end if section else None,
                caption=caption,
                summary=str(table.get("summary"))
                if table.get("summary")
                else None,
                rows=tuple(rows),
                truncated=truncated,
                source_url=source_url,
                source_sha256=source_sha,
                source_retrieved_at=retrieved,
                source_record=record,
            )
        )
    return tuple(tables), tuple(warnings)


def _markdown_tables(
    text: str,
    *,
    record: TableSourceRecord,
    issuer_name: str,
    table_offset: int,
    max_tables: int,
    max_rows_per_table: int,
    max_cells_per_row: int,
    max_cell_chars: int,
) -> tuple[tuple[SecFilingTableEvidence, ...], tuple[str, ...]]:
    accession, cik, _, form, filed, report, filename = _metadata(record)
    source_url, source_sha, retrieved = _source_values(record)
    section = record if isinstance(record, SecFilingNarrativeSection) else None
    lines = text.splitlines()
    tables: list[SecFilingTableEvidence] = []
    warnings: list[str] = []
    index = 0
    while index < len(lines):
        if not _is_markdown_table_start(lines, index):
            index += 1
            continue
        if len(tables) >= max_tables:
            warnings.append(
                f"Table limit {max_tables} reached for {accession} {filename}."
            )
            break
        start = index
        header = _markdown_cells(lines[index])
        index += 2  # header and separator
        raw_rows = [(header, start)]
        while (
            index < len(lines) and "|" in lines[index] and lines[index].strip()
        ):
            raw_rows.append((_markdown_cells(lines[index]), index))
            index += 1
        truncated = len(raw_rows) > max_rows_per_table
        rows: list[SecFilingTableRow] = []
        for row_index, (values, line_index) in enumerate(
            raw_rows[:max_rows_per_table]
        ):
            if len(values) > max_cells_per_row:
                truncated = True
                warnings.append(
                    f"Cell limit {max_cells_per_row} reached for "
                    f"{accession} {filename} table {table_offset + len(tables) + 1}."
                )
            cells = []
            for cell_index, value in enumerate(values[:max_cells_per_row]):
                text_truncated = len(value) > max_cell_chars
                if text_truncated:
                    truncated = True
                    value = value[:max_cell_chars]
                refs = tuple(re.findall(r"\[\^([^\]]+)\]", value))
                cells.append(
                    SecFilingTableCell(
                        row_index=row_index,
                        cell_index=cell_index,
                        cell_type="header" if row_index == 0 else "data",
                        text=value,
                        element_id=None,
                        source_line=(
                            section.line_start + line_index
                            if section is not None
                            else None
                        ),
                        references=refs,
                        text_truncated=text_truncated,
                    )
                )
            absolute_line = (
                section.line_start + line_index if section is not None else None
            )
            rows.append(
                SecFilingTableRow(
                    row_index=row_index,
                    cells=tuple(cells),
                    is_header=row_index == 0,
                    source_line=absolute_line,
                )
            )
        caption = None
        previous = start - 1
        while previous >= 0 and not lines[previous].strip():
            previous -= 1
        if previous >= 0:
            previous_line = _collapse(lines[previous]).strip("*_ ")
            if re.match(
                r"^(?:table|schedule|exhibit)\s+[\w.-]+",
                previous_line,
                re.IGNORECASE,
            ):
                caption = previous_line
        if truncated:
            warnings.append(
                f"Markdown table in {accession} {filename} was truncated "
                "by configured row/cell/text bounds."
            )
        table_number = table_offset + len(tables) + 1
        table_start_line = (
            section.line_start + start if section is not None else None
        )
        table_end_line = (
            section.line_start + raw_rows[-1][1]
            if section is not None
            else None
        )
        tables.append(
            SecFilingTableEvidence(
                table_id=f"{accession}:{filename}:{section.section_id if section else 'artifact'}:markdown-table-{table_number:04d}",
                issuer_cik=cik,
                issuer_name=issuer_name,
                accession_number=accession,
                form=form,
                filing_date=filed,
                report_date=report,
                filename=filename,
                source_format="markdown",
                table_order=table_number,
                element_id=None,
                source_line_start=table_start_line,
                source_line_end=table_end_line,
                section_id=section.section_id if section else None,
                section_line_start=section.line_start if section else None,
                section_line_end=section.line_end if section else None,
                caption=caption,
                summary=None,
                rows=tuple(rows),
                truncated=truncated,
                source_url=source_url,
                source_sha256=source_sha,
                source_retrieved_at=retrieved,
                source_record=record,
            )
        )
    return tuple(tables), tuple(warnings)


def _markdown_footnotes(
    text: str,
    *,
    record: TableSourceRecord,
    issuer_name: str,
    source_format: TableSourceFormat = "markdown",
) -> tuple[SecFilingFootnoteEvidence, ...]:
    accession, cik, _, form, filed, report, filename = _metadata(record)
    source_url, source_sha, retrieved = _source_values(record)
    section = record if isinstance(record, SecFilingNarrativeSection) else None
    lines = text.splitlines()
    result = []
    index = 0
    while index < len(lines):
        match = _FOOTNOTE_DEFINITION.match(lines[index])
        if match is None:
            index += 1
            continue
        start = index
        footnote_id = match.group(1)
        body = [match.group(2).strip()]
        index += 1
        while index < len(lines):
            line = lines[index]
            if not line.strip():
                if index + 1 < len(lines) and lines[index + 1].startswith(
                    (" ", "\t")
                ):
                    body.append("")
                    index += 1
                    continue
                break
            if line.startswith((" ", "\t")):
                body.append(line.strip())
                index += 1
                continue
            break
        end = max(start, index - 1)
        absolute_start = (
            section.line_start + start if section is not None else None
        )
        absolute_end = section.line_start + end if section is not None else None
        result.append(
            SecFilingFootnoteEvidence(
                footnote_id=footnote_id,
                issuer_cik=cik,
                issuer_name=issuer_name,
                accession_number=accession,
                form=form,
                filing_date=filed,
                report_date=report,
                filename=filename,
                source_format=source_format,
                text=_collapse(" ".join(body)),
                element_id=None,
                source_line_start=absolute_start,
                source_line_end=absolute_end,
                section_id=section.section_id if section else None,
                section_line_start=section.line_start if section else None,
                section_line_end=section.line_end if section else None,
                source_url=source_url,
                source_sha256=source_sha,
                source_retrieved_at=retrieved,
                source_record=record,
            )
        )
        if index < len(lines) and not lines[index].strip():
            index += 1
    return tuple(result)


def _is_html_filename(filename: str) -> bool:
    return filename.casefold().endswith((".htm", ".html", ".xhtml"))


def index_sec_filing_tables(
    *,
    filing_narratives: SecFilingNarrativeIndex | None = None,
    filing_archive: SecFilingArchiveCollection | None = None,
    max_tables: int = 1_000,
    max_rows_per_table: int = 1_000,
    max_cells_per_row: int = 100,
    max_cell_chars: int = 10_000,
    max_footnotes: int = 5_000,
) -> SecFilingTableIndex:
    """Index tables and explicit footnotes from already-collected SEC artifacts.

    Original archive HTML bytes are used when retained; otherwise extracted
    Markdown/text is parsed. If both input forms contain the same accession
    filename, the archive representation takes precedence to avoid duplicate
    tables. No SEC requests or PDF OCR occur in this operation.
    """
    for name, value in (
        ("max_tables", max_tables),
        ("max_rows_per_table", max_rows_per_table),
        ("max_cells_per_row", max_cells_per_row),
        ("max_cell_chars", max_cell_chars),
        ("max_footnotes", max_footnotes),
    ):
        if value < 1:
            raise ValueError(f"{name} must be at least 1")

    candidates: list[tuple[str, str]] = []
    if filing_narratives is not None:
        candidates.append(
            (filing_narratives.issuer_cik, filing_narratives.issuer_name)
        )
    if filing_archive is not None:
        candidates.append(
            (filing_archive.issuer.cik, filing_archive.issuer.name)
        )
    if not candidates:
        raise ValueError(
            "at least one SEC narrative or archive input is required"
        )
    issuer_cik, issuer_name = candidates[0]
    expected_cik = _cik_key(issuer_cik)
    for candidate_cik, candidate_name in candidates[1:]:
        if _cik_key(candidate_cik) != expected_cik:
            raise ValueError(
                "SEC table inputs must refer to the same issuer CIK; "
                f"received {issuer_cik!r} ({issuer_name}) and "
                f"{candidate_cik!r} ({candidate_name})"
            )

    tables: list[SecFilingTableEvidence] = []
    footnotes: list[SecFilingFootnoteEvidence] = []
    warnings: list[str] = []
    archived_files: set[tuple[str, str]] = set()

    if filing_archive is not None:
        warnings.extend(filing_archive.warnings)
        for archive in filing_archive.documents:
            warnings.extend(
                f"{archive.filing.accession_number}: {item}"
                for item in archive.warnings
            )
            wrapper = f"{archive.filing.accession_number.replace('-', '')}.txt"
            for artifact in archive.artifacts:
                archived_files.add(
                    (
                        artifact.filing.accession_number,
                        artifact.filename.casefold(),
                    )
                )
                if artifact.filename.casefold() == wrapper.casefold():
                    continue
                if artifact.error:
                    warnings.append(
                        f"{artifact.filing.accession_number} {artifact.filename}: "
                        f"{artifact.error}"
                    )
                    continue
                record = artifact
                local_tables: tuple[SecFilingTableEvidence, ...] = ()
                local_footnotes: tuple[SecFilingFootnoteEvidence, ...] = ()
                local_warnings: tuple[str, ...] = ()
                if artifact.raw_content and _is_html_filename(
                    artifact.filename
                ):
                    local_tables, local_warnings = _html_tables(
                        artifact.raw_content,
                        record=record,
                        source_format="html",
                        issuer_name=issuer_name,
                        table_offset=len(tables),
                        max_tables=max_tables - len(tables),
                        max_rows_per_table=max_rows_per_table,
                        max_cells_per_row=max_cells_per_row,
                        max_cell_chars=max_cell_chars,
                    )
                    try:
                        root = html.fromstring(
                            artifact.raw_content,
                            parser=html.HTMLParser(
                                recover=True, no_network=True
                            ),
                        )
                        local_footnotes = _html_footnotes(
                            root,
                            record=record,
                            source_format="html",
                            issuer_name=issuer_name,
                            max_footnotes=max_footnotes - len(footnotes),
                            referenced_ids=tuple(
                                dict.fromkeys(
                                    reference
                                    for table in local_tables
                                    for row in table.rows
                                    for cell in row.cells
                                    for reference in cell.references
                                )
                            ),
                        )
                        warnings.extend(
                            warning
                            for footnote in local_footnotes
                            for warning in footnote.warnings
                        )
                    except (etree.ParserError, ValueError) as error:
                        warnings.append(
                            f"Unable to parse HTML footnotes in "
                            f"{artifact.filing.accession_number} "
                            f"{artifact.filename}: {error}"
                        )
                elif artifact.content.strip():
                    if _HTML_TABLE.search(artifact.content):
                        local_tables, local_warnings = _html_tables(
                            artifact.content,
                            record=record,
                            source_format="html_fragment",
                            issuer_name=issuer_name,
                            table_offset=len(tables),
                            max_tables=max_tables - len(tables),
                            max_rows_per_table=max_rows_per_table,
                            max_cells_per_row=max_cells_per_row,
                            max_cell_chars=max_cell_chars,
                        )
                    else:
                        local_tables, local_warnings = _markdown_tables(
                            artifact.content,
                            record=record,
                            issuer_name=issuer_name,
                            table_offset=len(tables),
                            max_tables=max_tables - len(tables),
                            max_rows_per_table=max_rows_per_table,
                            max_cells_per_row=max_cells_per_row,
                            max_cell_chars=max_cell_chars,
                        )
                    local_footnotes = _markdown_footnotes(
                        artifact.content,
                        record=record,
                        issuer_name=issuer_name,
                    )
                    if _HTML_TABLE.search(artifact.content):
                        try:
                            root = html.fromstring(
                                artifact.content,
                                parser=html.HTMLParser(
                                    recover=True, no_network=True
                                ),
                            )
                            html_footnotes = _html_footnotes(
                                root,
                                record=record,
                                source_format="html_fragment",
                                issuer_name=issuer_name,
                                max_footnotes=max_footnotes - len(footnotes),
                                referenced_ids=tuple(
                                    dict.fromkeys(
                                        reference
                                        for table in local_tables
                                        for row in table.rows
                                        for cell in row.cells
                                        for reference in cell.references
                                    )
                                ),
                            )
                            local_footnotes = (
                                *local_footnotes,
                                *html_footnotes,
                            )
                            warnings.extend(
                                warning
                                for footnote in html_footnotes
                                for warning in footnote.warnings
                            )
                        except (etree.ParserError, ValueError) as error:
                            warnings.append(
                                f"Unable to parse HTML footnotes in "
                                f"{artifact.filing.accession_number} "
                                f"{artifact.filename}: {error}"
                            )
                elif artifact.raw_content is None:
                    warnings.append(
                        f"{artifact.filing.accession_number} {artifact.filename}: "
                        "no extracted text or retained HTML bytes were available."
                    )
                if artifact.source is None:
                    warnings.append(
                        f"{artifact.filing.accession_number} {artifact.filename}: "
                        "table evidence has no source URL/hash provenance."
                    )
                tables.extend(local_tables[: max_tables - len(tables)])
                footnotes.extend(
                    local_footnotes[: max_footnotes - len(footnotes)]
                )
                warnings.extend(local_warnings)
                if len(tables) >= max_tables:
                    warnings.append(f"Global table limit {max_tables} reached.")
                    break
                if len(footnotes) >= max_footnotes:
                    warnings.append(
                        f"Global footnote limit {max_footnotes} reached."
                    )

    if filing_narratives is not None:
        warnings.extend(filing_narratives.warnings)
        for section in filing_narratives.sections:
            if (
                section.accession_number,
                section.filename.casefold(),
            ) in archived_files:
                continue
            if _HTML_TABLE.search(section.text):
                local_tables, local_warnings = _html_tables(
                    section.text,
                    record=section,
                    source_format="html_fragment",
                    issuer_name=issuer_name,
                    table_offset=len(tables),
                    max_tables=max_tables - len(tables),
                    max_rows_per_table=max_rows_per_table,
                    max_cells_per_row=max_cells_per_row,
                    max_cell_chars=max_cell_chars,
                    line_offset=section.line_start - 1,
                )
            else:
                local_tables, local_warnings = _markdown_tables(
                    section.text,
                    record=section,
                    issuer_name=issuer_name,
                    table_offset=len(tables),
                    max_tables=max_tables - len(tables),
                    max_rows_per_table=max_rows_per_table,
                    max_cells_per_row=max_cells_per_row,
                    max_cell_chars=max_cell_chars,
                )
            local_footnotes = _markdown_footnotes(
                section.text,
                record=section,
                issuer_name=issuer_name,
            )
            if _HTML_TABLE.search(section.text):
                try:
                    root = html.fromstring(
                        section.text,
                        parser=html.HTMLParser(recover=True, no_network=True),
                    )
                    html_footnotes = _html_footnotes(
                        root,
                        record=section,
                        source_format="html_fragment",
                        issuer_name=issuer_name,
                        line_offset=section.line_start - 1,
                        max_footnotes=max_footnotes - len(footnotes),
                        referenced_ids=tuple(
                            dict.fromkeys(
                                reference
                                for table in local_tables
                                for row in table.rows
                                for cell in row.cells
                                for reference in cell.references
                            )
                        ),
                    )
                    local_footnotes = (*local_footnotes, *html_footnotes)
                    warnings.extend(
                        warning
                        for footnote in html_footnotes
                        for warning in footnote.warnings
                    )
                except (etree.ParserError, ValueError) as error:
                    warnings.append(
                        f"Unable to parse HTML footnotes in "
                        f"{section.accession_number} {section.filename}: {error}"
                    )
            tables.extend(local_tables[: max_tables - len(tables)])
            footnotes.extend(local_footnotes[: max_footnotes - len(footnotes)])
            warnings.extend(local_warnings)
            if len(tables) >= max_tables:
                warnings.append(f"Global table limit {max_tables} reached.")
                break
            if len(footnotes) >= max_footnotes:
                warnings.append(
                    f"Global footnote limit {max_footnotes} reached."
                )

    if not tables and not footnotes:
        warnings.append(
            "No addressable filing tables or explicit footnote definitions were "
            "found in the supplied extracted/retained source content."
        )
    return SecFilingTableIndex(
        issuer_cik=issuer_cik.zfill(10),
        issuer_name=issuer_name,
        tables=tuple(tables),
        footnotes=tuple(footnotes),
        warnings=tuple(dict.fromkeys(warnings)),
    )


__all__ = [
    "SecFilingFootnoteEvidence",
    "SecFilingTableCell",
    "SecFilingTableEvidence",
    "SecFilingTableIndex",
    "SecFilingTableRow",
    "index_sec_filing_tables",
]
