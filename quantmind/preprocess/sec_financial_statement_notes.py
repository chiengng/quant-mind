"""Parser for the SEC Financial Statement and Notes data-set ZIP files.

The SEC publishes flattened, as-filed TSV tables for XBRL submissions. This
module filters those tables to one issuer's accessions while retaining raw
field values and cross-table relationships for later accounting research.
"""

from __future__ import annotations

import csv
import io
import zipfile
from dataclasses import dataclass
from datetime import date
from threading import Lock
from typing import BinaryIO, Callable

from quantmind.preprocess.sec_edgar import SecIssuer, SecSource

_DATA_TABLES = ("sub", "num", "txt", "tag", "dim", "ren", "pre", "cal")
_MAX_CSV_FIELD_SIZE = 10_000_000
_CSV_FIELD_SIZE_LOCK = Lock()


@dataclass(frozen=True, slots=True)
class SecDatasetRow:
    """One source TSV row, preserving column order and lexical values."""

    fields: tuple[tuple[str, str], ...]

    def get(self, name: str) -> str | None:
        """Return one field by its lowercase source column name."""
        for key, value in self.fields:
            if key == name.lower():
                return value
        return None


@dataclass(frozen=True, slots=True)
class SecFinancialStatementNotesTable:
    """Rows selected from one table in a Financial Statement and Notes ZIP."""

    name: str
    rows: tuple[SecDatasetRow, ...]
    truncated: bool = False


@dataclass(frozen=True, slots=True)
class SecFinancialStatementNotesDataset:
    """Issuer-filtered tables from one SEC-published period archive."""

    source: SecSource
    accession_count: int
    tables: tuple[SecFinancialStatementNotesTable, ...]
    warnings: tuple[str, ...]

    def table(self, name: str) -> SecFinancialStatementNotesTable | None:
        """Return a table by its SEC short name (SUB, NUM, TXT, etc.)."""
        target = name.strip().lower()
        return next(
            (table for table in self.tables if table.name == target), None
        )


@dataclass(frozen=True, slots=True)
class SecFinancialStatementNotesCollection:
    """Financial Statement and Notes archives collected for one issuer."""

    issuer: SecIssuer
    datasets: tuple[SecFinancialStatementNotesDataset, ...]
    warnings: tuple[str, ...]
    discovery_sources: tuple[SecSource, ...] = ()

    @property
    def sources(self) -> tuple[SecSource, ...]:
        """Return SEC index-page and ZIP provenance records in collection order."""
        return self.discovery_sources + tuple(
            dataset.source for dataset in self.datasets
        )


def _parse_filed_date(value: str | None) -> date | None:
    """Parse the SEC dataset's YYYYMMDD filing-date representation."""
    if not value:
        return None
    raw = value.strip()
    try:
        if len(raw) == 8 and raw.isdigit():
            return date(int(raw[:4]), int(raw[4:6]), int(raw[6:8]))
        return date.fromisoformat(raw[:10])
    except ValueError:
        return None


def _find_table_members(
    archive: zipfile.ZipFile, *, max_entries: int, max_uncompressed_bytes: int
) -> tuple[dict[str, zipfile.ZipInfo], tuple[str, ...]]:
    """Find the known TSV members and reject oversized or unsafe ZIPs."""
    members = archive.infolist()
    if len(members) > max_entries:
        raise ValueError(
            f"SEC data-set ZIP has {len(members)} entries; limit is {max_entries}"
        )
    uncompressed = sum(member.file_size for member in members)
    if uncompressed > max_uncompressed_bytes:
        raise ValueError(
            "SEC data-set ZIP uncompressed size "
            f"{uncompressed} exceeds limit {max_uncompressed_bytes}"
        )

    selected: dict[str, zipfile.ZipInfo] = {}
    warnings: list[str] = []
    for member in members:
        if member.is_dir():
            continue
        normalized = member.filename.replace("\\", "/")
        parts = normalized.split("/")
        if normalized.startswith("/") or any(
            part in {".", ".."} for part in parts
        ):
            raise ValueError(
                f"SEC data-set ZIP contains unsafe member path: {member.filename!r}"
            )
        if member.flag_bits & 0x1:
            raise ValueError(
                f"SEC data-set ZIP contains encrypted member: {member.filename!r}"
            )
        short_name = parts[-1].lower()
        if short_name not in {
            f"{name}.{extension}"
            for name in _DATA_TABLES
            for extension in ("txt", "tsv")
        }:
            continue
        table = short_name.rsplit(".", 1)[0]
        if table in selected:
            raise ValueError(
                f"SEC data-set ZIP contains multiple {table.upper()} tables"
            )
        selected[table] = member

    if "sub" not in selected:
        raise ValueError("SEC data-set ZIP is missing the required SUB table")
    for table in _DATA_TABLES:
        if table not in selected:
            warnings.append(
                f"SEC data-set ZIP is missing the optional {table.upper()} table"
            )
    return selected, tuple(warnings)


def _read_table(
    archive: zipfile.ZipFile,
    member: zipfile.ZipInfo,
    *,
    max_rows: int,
    include: Callable[[dict[str, str]], bool],
) -> tuple[tuple[SecDatasetRow, ...], bool]:
    """Read selected TSV rows with a bounded allowance for long text blocks."""
    rows: list[SecDatasetRow] = []
    truncated = False
    # csv.field_size_limit is process-global. Serialize changes and restore the
    # caller's setting so large SEC text blocks do not leak a global side effect.
    with _CSV_FIELD_SIZE_LOCK:
        previous_field_limit = csv.field_size_limit()
        csv.field_size_limit(max(previous_field_limit, _MAX_CSV_FIELD_SIZE))
        try:
            with archive.open(member, "r") as binary:
                with io.TextIOWrapper(
                    binary, encoding="utf-8-sig", errors="strict", newline=""
                ) as stream:
                    reader = csv.DictReader(stream, delimiter="\t")
                    headers = tuple(
                        str(name).strip().lower()
                        for name in (reader.fieldnames or ())
                        if name is not None
                    )
                    if not headers:
                        raise ValueError(
                            f"SEC data-set table {member.filename!r} has no header"
                        )
                    for raw in reader:
                        normalized = {
                            str(key).strip().lower(): (value or "")
                            for key, value in raw.items()
                            if key is not None
                        }
                        if not include(normalized):
                            continue
                        if len(rows) >= max_rows:
                            truncated = True
                            break
                        rows.append(
                            SecDatasetRow(
                                tuple(
                                    (header, normalized.get(header, ""))
                                    for header in headers
                                )
                            )
                        )
        finally:
            csv.field_size_limit(previous_field_limit)
    return tuple(rows), truncated


def parse_sec_financial_statement_notes_archive(
    archive_file: BinaryIO,
    issuer: SecIssuer,
    *,
    forms: tuple[str, ...] = ("10-K", "10-Q", "10-K/A", "10-Q/A"),
    start_date: date | None = None,
    end_date: date | None = None,
    max_rows_per_table: int = 250_000,
    max_archive_entries: int = 32,
    max_uncompressed_bytes: int = 5_000_000_000,
) -> tuple[tuple[SecFinancialStatementNotesTable, ...], int, tuple[str, ...]]:
    """Parse one SEC notes archive and retain only the selected issuer's facts.

    SUB selects filings by registrant CIK, filing date and form. NUM, TXT, REN,
    PRE and CAL are then filtered by accession. TAG and DIM are filtered by the
    tag/version and dimension hashes referenced by those selected records.
    Source values remain strings to avoid altering SEC precision, scale or
    as-filed lexical representations.
    """
    if max_rows_per_table < 1:
        raise ValueError("max_rows_per_table must be positive")
    if max_archive_entries < 1 or max_uncompressed_bytes < 1:
        raise ValueError("SEC data-set archive limits must be positive")

    warnings: list[str] = []
    try:
        archive_context = zipfile.ZipFile(archive_file)
    except (OSError, zipfile.BadZipFile) as exc:
        raise ValueError(
            f"SEC financial statement archive is not a valid ZIP: {exc}"
        ) from exc

    with archive_context as archive:
        members, member_warnings = _find_table_members(
            archive,
            max_entries=max_archive_entries,
            max_uncompressed_bytes=max_uncompressed_bytes,
        )
        warnings.extend(member_warnings)
        issuer_cik = str(int(issuer.cik))
        allowed_forms = set(forms)

        def include_submission(row: dict[str, str]) -> bool:
            try:
                row_cik = str(int(row.get("cik", "")))
            except ValueError:
                return False
            if (
                row_cik != issuer_cik
                or row.get("form", "") not in allowed_forms
            ):
                return False
            filed = _parse_filed_date(row.get("filed"))
            if start_date is not None and (filed is None or filed < start_date):
                return False
            if end_date is not None and (filed is None or filed > end_date):
                return False
            return bool(row.get("adsh"))

        submission_rows, sub_truncated = _read_table(
            archive,
            members["sub"],
            max_rows=max_rows_per_table,
            include=include_submission,
        )
        if sub_truncated:
            warnings.append(
                "SUB table row limit reached; submission rows were truncated."
            )
        accessions = {
            row.get("adsh") for row in submission_rows if row.get("adsh")
        }
        if not accessions:
            warnings.append(
                "No SEC Financial Statement and Notes submissions matched this "
                "issuer, form selection and filing-date range."
            )

        tables: dict[str, SecFinancialStatementNotesTable] = {
            "sub": SecFinancialStatementNotesTable(
                "sub", submission_rows, sub_truncated
            )
        }
        tag_keys: set[tuple[str, str]] = set()
        dimension_hashes: set[str] = set()

        for table_name in ("num", "txt", "ren", "pre", "cal"):
            member = members.get(table_name)
            if member is None:
                tables[table_name] = SecFinancialStatementNotesTable(
                    table_name, ()
                )
                continue
            rows, truncated = _read_table(
                archive,
                member,
                max_rows=max_rows_per_table,
                include=lambda row: row.get("adsh") in accessions,
            )
            tables[table_name] = SecFinancialStatementNotesTable(
                table_name, rows, truncated
            )
            if truncated:
                warnings.append(
                    f"{table_name.upper()} table row limit reached; selected rows "
                    "were truncated."
                )
            for row in rows:
                tag = row.get("tag")
                version = row.get("version")
                if tag and version:
                    tag_keys.add((tag, version))
                dimh = row.get("dimh")
                if dimh and dimh != "0":
                    dimension_hashes.add(dimh)
                if table_name == "cal":
                    for tag_field, version_field in (
                        ("ptag", "pversion"),
                        ("ctag", "cversion"),
                    ):
                        related_tag = row.get(tag_field)
                        related_version = row.get(version_field)
                        if related_tag and related_version:
                            tag_keys.add((related_tag, related_version))

        tag_member = members.get("tag")
        if tag_member is not None:
            tag_rows, truncated = _read_table(
                archive,
                tag_member,
                max_rows=max_rows_per_table,
                include=lambda row: (
                    row.get("tag", ""),
                    row.get("version", ""),
                )
                in tag_keys,
            )
            tables["tag"] = SecFinancialStatementNotesTable(
                "tag", tag_rows, truncated
            )
            if truncated:
                warnings.append(
                    "TAG table row limit reached; tag rows were truncated."
                )
        else:
            tables["tag"] = SecFinancialStatementNotesTable("tag", ())

        dim_member = members.get("dim")
        if dim_member is not None:
            dim_rows, truncated = _read_table(
                archive,
                dim_member,
                max_rows=max_rows_per_table,
                include=lambda row: row.get("dimh", "") in dimension_hashes,
            )
            tables["dim"] = SecFinancialStatementNotesTable(
                "dim", dim_rows, truncated
            )
            if truncated:
                warnings.append(
                    "DIM table row limit reached; dimension rows were truncated."
                )
        else:
            tables["dim"] = SecFinancialStatementNotesTable("dim", ())

        ordered_tables = tuple(
            tables.get(name, SecFinancialStatementNotesTable(name, ()))
            for name in _DATA_TABLES
        )
        return ordered_tables, len(accessions), tuple(warnings)
