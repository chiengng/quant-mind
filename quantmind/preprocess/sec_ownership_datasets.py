"""SEC Form 345 insider and Form 13F holdings data-set parsers.

Both SEC data sets are global ZIP archives. Form 345 submissions are filtered
by issuer CIK; Form 13F information-table rows are filtered by security CUSIP.
The parsers preserve the flattened source values as strings and retain table
relationships through SEC accession numbers.
"""

from __future__ import annotations

import csv
import io
import re
import stat
import zipfile
from dataclasses import dataclass
from datetime import date, datetime
from pathlib import PurePosixPath
from typing import BinaryIO, Callable

from quantmind.preprocess.sec_edgar import SecIssuer, SecSource
from quantmind.preprocess.sec_financial_statement_notes import SecDatasetRow

_INSIDER_TABLES = (
    "submission",
    "reportingowner",
    "nonderiv_trans",
    "nonderiv_holding",
    "deriv_trans",
    "deriv_holding",
    "footnotes",
    "owner_signature",
)
_FORM13F_TABLES = (
    "submission",
    "coverpage",
    "othermanager",
    "signature",
    "summarypage",
    "othermanager2",
    "infotable",
)
_CUSIP_RE = re.compile(r"^[A-Z0-9]{9}$")


@dataclass(frozen=True, slots=True)
class SecOwnershipTable:
    """Selected rows from one SEC ownership-data table."""

    name: str
    rows: tuple[SecDatasetRow, ...]
    truncated: bool = False


@dataclass(frozen=True, slots=True)
class SecInsiderTransactionsDataset:
    """One quarterly Form 345 archive filtered to an issuer's CIK."""

    source: SecSource
    issuer: SecIssuer
    accession_count: int
    tables: tuple[SecOwnershipTable, ...]
    warnings: tuple[str, ...]

    def table(self, name: str) -> SecOwnershipTable | None:
        """Return one table by its SEC short name."""
        target = name.strip().lower()
        return next((item for item in self.tables if item.name == target), None)


@dataclass(frozen=True, slots=True)
class SecInsiderTransactionsCollection:
    """Insider ownership data collected for one issuer across ZIP periods."""

    issuer: SecIssuer
    datasets: tuple[SecInsiderTransactionsDataset, ...]
    warnings: tuple[str, ...]
    discovery_sources: tuple[SecSource, ...] = ()

    @property
    def sources(self) -> tuple[SecSource, ...]:
        """Return SEC index-page and ZIP provenance records in collection order."""
        return self.discovery_sources + tuple(
            dataset.source for dataset in self.datasets
        )


@dataclass(frozen=True, slots=True)
class SecForm13FDataset:
    """One Form 13F period ZIP filtered to specified security CUSIPs."""

    source: SecSource
    cusips: tuple[str, ...]
    accession_count: int
    tables: tuple[SecOwnershipTable, ...]
    warnings: tuple[str, ...]

    def table(self, name: str) -> SecOwnershipTable | None:
        """Return one table by its SEC short name."""
        target = name.strip().lower()
        return next((item for item in self.tables if item.name == target), None)


@dataclass(frozen=True, slots=True)
class SecForm13FCollection:
    """Institutional Form 13F records for one or more security CUSIPs."""

    cusips: tuple[str, ...]
    datasets: tuple[SecForm13FDataset, ...]
    warnings: tuple[str, ...]
    discovery_sources: tuple[SecSource, ...] = ()

    @property
    def sources(self) -> tuple[SecSource, ...]:
        """Return SEC index-page and ZIP provenance records in collection order."""
        return self.discovery_sources + tuple(
            dataset.source for dataset in self.datasets
        )


def normalize_cusips(cusips: tuple[str, ...]) -> tuple[str, ...]:
    """Normalize and validate a non-empty collection of nine-character CUSIPs."""
    if (
        isinstance(cusips, str)
        or not cusips
        or any(not isinstance(value, str) for value in cusips)
    ):
        raise ValueError(
            "cusips must be a non-empty tuple of nine-character string IDs"
        )
    normalized = tuple(dict.fromkeys(value.strip().upper() for value in cusips))
    if any(not _CUSIP_RE.fullmatch(value) for value in normalized):
        raise ValueError(
            "each CUSIP must contain exactly nine letters or digits"
        )
    return normalized


def _parse_sec_date(value: str | None) -> date | None:
    """Parse dates used in the SEC flat files without guessing ambiguous formats."""
    if not value:
        return None
    raw = value.strip()
    if not raw:
        return None
    for fmt in ("%d-%b-%Y", "%Y%m%d", "%Y-%m-%d"):
        try:
            return datetime.strptime(raw.upper(), fmt).date()
        except ValueError:
            continue
    return None


def _normalize_cik(value: str | None) -> str | None:
    """Normalize a decimal CIK while rejecting malformed values."""
    if not value or not value.strip().isdigit():
        return None
    return str(int(value.strip())).zfill(10)


def _find_members(
    archive: zipfile.ZipFile,
    *,
    table_names: tuple[str, ...],
    max_entries: int,
    max_uncompressed_bytes: int,
) -> tuple[dict[str, zipfile.ZipInfo], tuple[str, ...]]:
    """Locate known TSV/TXT members without extracting them to disk."""
    members = archive.infolist()
    if len(members) > max_entries:
        raise ValueError(
            f"SEC ownership ZIP has {len(members)} entries; limit is {max_entries}"
        )
    uncompressed = sum(member.file_size for member in members)
    if uncompressed > max_uncompressed_bytes:
        raise ValueError(
            "SEC ownership ZIP uncompressed size "
            f"{uncompressed} exceeds limit {max_uncompressed_bytes}"
        )

    aliases = {name: {name} for name in table_names}
    if "signature" in aliases:
        aliases["signature"].add("signatureblock")
    expected = {
        alias: table for table, names in aliases.items() for alias in names
    }
    selected: dict[str, zipfile.ZipInfo] = {}
    for member in members:
        if member.is_dir():
            continue
        normalized = member.filename.replace("\\", "/")
        if normalized.startswith("/") or any(
            part in {".", ".."} for part in normalized.split("/")
        ):
            raise ValueError(
                f"SEC ownership ZIP contains unsafe member path: {member.filename!r}"
            )
        unix_mode = member.external_attr >> 16
        if stat.S_ISLNK(unix_mode):
            raise ValueError(
                f"SEC ownership ZIP contains symbolic link: {member.filename!r}"
            )
        if member.flag_bits & 0x1:
            raise ValueError(
                f"SEC ownership ZIP contains encrypted member: {member.filename!r}"
            )
        path = PurePosixPath(normalized)
        extension = path.suffix.lower()
        if extension not in {".tsv", ".txt"}:
            continue
        alias = path.stem.lower()
        table = expected.get(alias)
        if table is None:
            continue
        if table in selected:
            raise ValueError(
                f"SEC ownership ZIP contains multiple {table.upper()} tables"
            )
        selected[table] = member

    if "submission" not in selected:
        raise ValueError(
            "SEC ownership ZIP is missing the required SUBMISSION table"
        )
    warnings = tuple(
        f"SEC ownership ZIP is missing the optional {name.upper()} table"
        for name in table_names
        if name not in selected and name != "submission"
    )
    return selected, warnings


def _read_rows(
    archive: zipfile.ZipFile,
    member: zipfile.ZipInfo,
    *,
    max_rows: int,
    include: Callable[[dict[str, str]], bool],
    required_columns: tuple[str, ...] = (),
) -> tuple[tuple[SecDatasetRow, ...], bool]:
    """Read a tab-delimited member while bounding retained matching rows."""
    rows: list[SecDatasetRow] = []
    truncated = False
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
                    f"SEC ownership table {member.filename!r} has no header"
                )
            missing = set(required_columns) - set(headers)
            if missing:
                raise ValueError(
                    f"SEC ownership table {member.filename!r} is missing columns: "
                    + ", ".join(sorted(missing))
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
    return tuple(rows), truncated


def _parse_archive(
    archive_file: BinaryIO,
    *,
    table_names: tuple[str, ...],
    max_rows_per_table: int,
    max_archive_entries: int,
    max_uncompressed_bytes: int,
) -> tuple[
    zipfile.ZipFile,
    dict[str, zipfile.ZipInfo],
    list[str],
]:
    if max_rows_per_table < 1:
        raise ValueError("max_rows_per_table must be positive")
    if max_archive_entries < 1 or max_uncompressed_bytes < 1:
        raise ValueError("SEC ownership archive limits must be positive")
    try:
        archive = zipfile.ZipFile(archive_file)
    except (OSError, zipfile.BadZipFile) as exc:
        raise ValueError(
            f"SEC ownership archive is not a valid ZIP: {exc}"
        ) from exc
    try:
        members, member_warnings = _find_members(
            archive,
            table_names=table_names,
            max_entries=max_archive_entries,
            max_uncompressed_bytes=max_uncompressed_bytes,
        )
    except BaseException:
        archive.close()
        raise
    return archive, members, list(member_warnings)


def parse_sec_insider_transactions_archive(
    archive_file: BinaryIO,
    issuer: SecIssuer,
    *,
    forms: tuple[str, ...] = ("3", "3/A", "4", "4/A", "5", "5/A"),
    start_date: date | None = None,
    end_date: date | None = None,
    max_rows_per_table: int = 500_000,
    max_archive_entries: int = 32,
    max_uncompressed_bytes: int = 2_000_000_000,
) -> tuple[tuple[SecOwnershipTable, ...], int, tuple[str, ...]]:
    """Select Form 3/4/5 submissions by issuer CIK and their related rows."""
    archive, members, warnings = _parse_archive(
        archive_file,
        table_names=_INSIDER_TABLES,
        max_rows_per_table=max_rows_per_table,
        max_archive_entries=max_archive_entries,
        max_uncompressed_bytes=max_uncompressed_bytes,
    )
    try:
        allowed_forms = {form.upper() for form in forms}

        def include_submission(row: dict[str, str]) -> bool:
            if _normalize_cik(row.get("issuercik")) != issuer.cik.zfill(10):
                return False
            if (
                row.get("document_type", "").strip().upper()
                not in allowed_forms
            ):
                return False
            filed = _parse_sec_date(row.get("filing_date"))
            if start_date is not None and (filed is None or filed < start_date):
                return False
            if end_date is not None and (filed is None or filed > end_date):
                return False
            return bool(row.get("accession_number"))

        submission_rows, truncated = _read_rows(
            archive,
            members["submission"],
            max_rows=max_rows_per_table,
            include=include_submission,
            required_columns=("accession_number", "issuercik", "document_type"),
        )
        if truncated:
            warnings.append(
                "SUBMISSION table row limit reached; submission rows were truncated."
            )
        accessions = {
            row.get("accession_number")
            for row in submission_rows
            if row.get("accession_number")
        }
        if not accessions:
            warnings.append(
                "No Form 345 submissions matched this issuer and filters."
            )

        tables: dict[str, SecOwnershipTable] = {
            "submission": SecOwnershipTable(
                "submission", submission_rows, truncated
            )
        }
        for table_name in _INSIDER_TABLES:
            if table_name == "submission":
                continue
            member = members.get(table_name)
            if member is None:
                tables[table_name] = SecOwnershipTable(table_name, ())
                continue
            rows, was_truncated = _read_rows(
                archive,
                member,
                max_rows=max_rows_per_table,
                include=lambda row: row.get("accession_number") in accessions,
                required_columns=("accession_number",),
            )
            tables[table_name] = SecOwnershipTable(
                table_name, rows, was_truncated
            )
            if was_truncated:
                warnings.append(
                    f"{table_name.upper()} table row limit reached; selected rows "
                    "were truncated."
                )
        return (
            tuple(tables[name] for name in _INSIDER_TABLES),
            len(accessions),
            tuple(warnings),
        )
    finally:
        archive.close()


def parse_sec_form13f_archive(
    archive_file: BinaryIO,
    cusips: tuple[str, ...],
    *,
    forms: tuple[str, ...] = ("13F-HR", "13F-HR/A"),
    start_date: date | None = None,
    end_date: date | None = None,
    max_rows_per_table: int = 500_000,
    max_archive_entries: int = 32,
    max_uncompressed_bytes: int = 5_000_000_000,
) -> tuple[tuple[SecOwnershipTable, ...], int, tuple[str, ...]]:
    """Select 13F filings containing one or more requested CUSIPs."""
    normalized_cusips = set(normalize_cusips(cusips))
    archive, members, warnings = _parse_archive(
        archive_file,
        table_names=_FORM13F_TABLES,
        max_rows_per_table=max_rows_per_table,
        max_archive_entries=max_archive_entries,
        max_uncompressed_bytes=max_uncompressed_bytes,
    )
    try:

        def include_submission(row: dict[str, str]) -> bool:
            submission_type = row.get("submissiontype", "").strip().upper()
            if forms and submission_type not in {
                form.upper() for form in forms
            }:
                return False
            filed = _parse_sec_date(row.get("filing_date"))
            if start_date is not None and (filed is None or filed < start_date):
                return False
            if end_date is not None and (filed is None or filed > end_date):
                return False
            return bool(row.get("accession_number"))

        submission_rows, sub_truncated = _read_rows(
            archive,
            members["submission"],
            max_rows=max_rows_per_table,
            include=include_submission,
            required_columns=("accession_number", "submissiontype"),
        )
        if sub_truncated:
            warnings.append(
                "SUBMISSION table row limit reached; submission rows were truncated."
            )
        candidate_accessions = {
            row.get("accession_number")
            for row in submission_rows
            if row.get("accession_number")
        }
        infotable_member = members.get("infotable")
        if infotable_member is None:
            raise ValueError(
                "SEC Form 13F ZIP is missing the required INFOTABLE table"
            )
        matching_rows, info_truncated = _read_rows(
            archive,
            infotable_member,
            max_rows=max_rows_per_table,
            include=lambda row: (
                row.get("accession_number") in candidate_accessions
                and row.get("cusip", "").strip().upper() in normalized_cusips
            ),
            required_columns=("accession_number", "cusip"),
        )
        accessions = {
            row.get("accession_number")
            for row in matching_rows
            if row.get("accession_number")
        }
        if not accessions:
            warnings.append(
                "No Form 13F information-table rows matched the requested CUSIPs "
                "and filing-date range."
            )
        if info_truncated:
            warnings.append(
                "INFOTABLE matching-row limit reached; selected holdings were truncated."
            )
        tables: dict[str, SecOwnershipTable] = {
            "submission": SecOwnershipTable(
                "submission",
                tuple(
                    row
                    for row in submission_rows
                    if row.get("accession_number") in accessions
                ),
                sub_truncated,
            ),
            "infotable": SecOwnershipTable(
                "infotable", matching_rows, info_truncated
            ),
        }
        for table_name in _FORM13F_TABLES:
            if table_name in {"submission", "infotable"}:
                continue
            member = members.get(table_name)
            if member is None:
                tables[table_name] = SecOwnershipTable(table_name, ())
                continue
            rows, was_truncated = _read_rows(
                archive,
                member,
                max_rows=max_rows_per_table,
                include=lambda row: row.get("accession_number") in accessions,
                required_columns=("accession_number",),
            )
            tables[table_name] = SecOwnershipTable(
                table_name, rows, was_truncated
            )
            if was_truncated:
                warnings.append(
                    f"{table_name.upper()} table row limit reached; selected rows "
                    "were truncated."
                )
        if sub_truncated:
            warnings.append(
                "The submission table was truncated before matching; some 13F "
                "filings may be absent from this result."
            )
        return (
            tuple(tables[name] for name in _FORM13F_TABLES),
            len(accessions),
            tuple(warnings),
        )
    finally:
        archive.close()
