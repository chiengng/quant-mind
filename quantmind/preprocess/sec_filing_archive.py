"""SEC filing accession-directory inventory and content extraction.

The archive manifest is authoritative for the files that EDGAR publishes beside
an accession. All paths and transfers are constrained to that accession folder;
file count, per-file bytes and nested archive expansion are separately bounded.
"""

from __future__ import annotations

import io
import json
import posixpath
import re
import zipfile
from dataclasses import dataclass
from pathlib import PurePosixPath
from typing import Any
from xml.etree import ElementTree as ET

from quantmind.preprocess.format import html_to_markdown, pdf_to_markdown

_CONTROL_CHARS = re.compile(r"[\x00-\x1f\x7f]")
_DOCTYPE_OR_ENTITY = re.compile(rb"<!\s*(?:DOCTYPE|ENTITY)\b", re.IGNORECASE)
_TEXT_SUFFIXES = {
    ".cal",
    ".csv",
    ".def",
    ".htm",
    ".html",
    ".json",
    ".lab",
    ".pre",
    ".sgml",
    ".txt",
    ".xhtml",
    ".xml",
    ".xsd",
}
_HTML_SUFFIXES = {".htm", ".html", ".xhtml"}
_PDF_SUFFIXES = {".pdf"}
_XLSX_SUFFIXES = {".xlsx"}
_OFFICE_SUFFIXES = {".docx", ".pptx"}
_ZIP_SUFFIXES = {".zip"}
_EXCLUDED_INDEX_FILES = {"index.html", "index.json", "index.xml"}


@dataclass(frozen=True, slots=True)
class SecFilingArchiveEntry:
    """One safe file entry advertised by an SEC accession index."""

    name: str
    size: int | None
    file_type: str | None
    last_modified: str | None


def _safe_archive_name(value: Any) -> str | None:
    if not isinstance(value, str) or not value or _CONTROL_CHARS.search(value):
        return None
    if "\\" in value or value.startswith("/") or value.startswith("\\"):
        return None
    path = PurePosixPath(value)
    if path.is_absolute() or any(
        part in {"", ".", ".."} for part in value.split("/")
    ):
        return None
    if path.as_posix() != value or not path.name:
        return None
    return value


def parse_filing_archive_index(
    source: str | bytes, *, max_entries: int = 5_000
) -> tuple[tuple[SecFilingArchiveEntry, ...], tuple[str, ...]]:
    """Parse EDGAR's accession-folder index.json while rejecting unsafe paths."""
    if max_entries < 1:
        raise ValueError("max_entries must be positive")
    try:
        payload = json.loads(source)
    except (TypeError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise ValueError(
            f"Invalid SEC filing archive index JSON: {exc}"
        ) from exc
    directory = payload.get("directory") if isinstance(payload, dict) else None
    items = directory.get("item") if isinstance(directory, dict) else None
    if not isinstance(items, list):
        raise ValueError("SEC filing archive index must contain directory.item")

    entries: list[SecFilingArchiveEntry] = []
    warnings: list[str] = []
    seen: set[str] = set()
    for item in items:
        if not isinstance(item, dict):
            warnings.append("Ignored a non-object SEC archive index entry.")
            continue
        raw_name = item.get("name")
        name = _safe_archive_name(raw_name)
        if name is None:
            if isinstance(raw_name, str):
                unsafe_name = repr(raw_name[:128])
                if len(raw_name) > 128:
                    unsafe_name += "..."
            else:
                unsafe_name = type(raw_name).__name__
            warnings.append(
                "Ignored an SEC archive entry with unsafe filename "
                f"{unsafe_name}."
            )
            continue
        if name in _EXCLUDED_INDEX_FILES:
            continue
        if name in seen:
            warnings.append(f"Ignored duplicate SEC archive entry {name!r}.")
            continue
        seen.add(name)

        raw_size = item.get("size")
        size: int | None = None
        if raw_size not in (None, ""):
            try:
                size = int(raw_size)
                if size < 0:
                    raise ValueError
            except (TypeError, ValueError):
                warnings.append(
                    f"Invalid file size for SEC archive entry {name!r}."
                )
                size = None
        file_type = item.get("type")
        modified = item.get("last-modified")
        entries.append(
            SecFilingArchiveEntry(
                name=name,
                size=size,
                file_type=file_type if isinstance(file_type, str) else None,
                last_modified=modified if isinstance(modified, str) else None,
            )
        )
        if len(entries) >= max_entries:
            if len(items) > len(seen):
                warnings.append(
                    "SEC archive manifest entry limit reached; "
                    "remaining entries were omitted."
                )
            break
    return tuple(entries), tuple(dict.fromkeys(warnings))


def _decode_text(raw: bytes, encoding: str | None) -> str:
    candidates = [encoding, "utf-8-sig", "utf-16", "latin-1"]
    for candidate in candidates:
        if not candidate:
            continue
        try:
            return raw.decode(candidate)
        except (LookupError, UnicodeDecodeError):
            continue
    return raw.decode("utf-8", errors="replace")


def _safe_zip_member(name: str) -> bool:
    if not name or _CONTROL_CHARS.search(name) or "\\" in name:
        return False
    path = PurePosixPath(name)
    return (
        not path.is_absolute()
        and all(part not in {"", ".", ".."} for part in name.split("/"))
        and path.as_posix() == name
    )


def _read_zip_member(
    archive: zipfile.ZipFile, info: zipfile.ZipInfo, remaining: int
) -> bytes:
    if info.file_size < 0 or info.file_size > remaining:
        raise ValueError("Nested archive uncompressed-byte limit reached")
    with archive.open(info) as stream:
        raw = stream.read(remaining + 1)
    if len(raw) > remaining or len(raw) != info.file_size:
        raise ValueError("Nested archive member exceeded its declared size")
    return raw


def _parse_xml(raw: bytes) -> ET.Element:
    if _DOCTYPE_OR_ENTITY.search(raw):
        raise ValueError("DTD and entity declarations are not accepted")
    return ET.fromstring(raw)


def _xlsx_text(
    raw: bytes, *, max_uncompressed_bytes: int, max_entries: int
) -> str:
    """Extract cell values and formulas from an XLSX without a workbook dependency."""
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        infos = [item for item in archive.infolist() if not item.is_dir()]
        if len(infos) > max_entries:
            raise ValueError("XLSX entry-count limit reached")
        total = sum(item.file_size for item in infos)
        if total > max_uncompressed_bytes:
            raise ValueError("XLSX uncompressed-byte limit reached")
        names = {item.filename for item in infos}
        if "xl/workbook.xml" not in names:
            raise ValueError("XLSX archive has no xl/workbook.xml")
        shared: list[str] = []
        if "xl/sharedStrings.xml" in names:
            root = _parse_xml(archive.read("xl/sharedStrings.xml"))
            shared = [
                "".join(node.itertext())
                for node in root
                if node.tag.endswith("}si") or node.tag == "si"
            ]

        workbook = _parse_xml(archive.read("xl/workbook.xml"))
        rel_root = _parse_xml(archive.read("xl/_rels/workbook.xml.rels"))
        rels = {
            relation.attrib.get("Id", ""): relation.attrib.get("Target", "")
            for relation in rel_root
            if relation.tag.endswith("}Relationship")
        }
        output: list[str] = []
        for sheet in workbook.iter():
            if not sheet.tag.endswith("}sheet"):
                continue
            sheet_name = sheet.attrib.get("name", "Sheet")
            relation_id = next(
                (
                    value
                    for key, value in sheet.attrib.items()
                    if key.endswith("}id")
                ),
                "",
            )
            target = rels.get(relation_id)
            if not target:
                continue
            target_path = posixpath.normpath(
                target.lstrip("/")
                if target.startswith("/")
                else posixpath.join("xl", target)
            )
            if not target_path.startswith("xl/") or target_path not in names:
                continue
            worksheet = _parse_xml(archive.read(target_path))
            output.append(f"Sheet: {sheet_name}")
            for row in worksheet.iter():
                if not row.tag.endswith("}row"):
                    continue
                cells: list[str] = []
                for cell in list(row):
                    if not cell.tag.endswith("}c"):
                        continue
                    reference = cell.attrib.get("r", "")
                    cell_type = cell.attrib.get("t")
                    formula = next(
                        (
                            child.text or ""
                            for child in list(cell)
                            if child.tag.endswith("}f")
                        ),
                        "",
                    )
                    value = next(
                        (
                            child.text or ""
                            for child in list(cell)
                            if child.tag.endswith("}v")
                        ),
                        "",
                    )
                    if cell_type == "s" and value:
                        try:
                            value = shared[int(value)]
                        except (ValueError, IndexError):
                            pass
                    elif cell_type == "inlineStr":
                        inline_value = next(
                            (
                                child
                                for child in list(cell)
                                if child.tag.endswith("}is")
                            ),
                            None,
                        )
                        value = (
                            "".join(inline_value.itertext())
                            if inline_value is not None
                            else ""
                        )
                    if formula:
                        value = f"{value} [formula: {formula}]".strip()
                    if reference or value:
                        cells.append(f"{reference}={value}")
                if cells:
                    output.append(" | ".join(cells))
        return "\n".join(output).strip()


def _office_text(
    raw: bytes,
    *,
    suffix: str,
    max_uncompressed_bytes: int,
    max_entries: int,
) -> str:
    """Extract text runs from DOCX/PPTX OOXML packages without extra libraries."""
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        infos = [item for item in archive.infolist() if not item.is_dir()]
        if len(infos) > max_entries:
            raise ValueError("Office document entry-count limit reached")
        total = sum(item.file_size for item in infos)
        if total > max_uncompressed_bytes:
            raise ValueError("Office document uncompressed-byte limit reached")
        if suffix == ".docx":
            selected = [
                item
                for item in infos
                if item.filename == "word/document.xml"
                or re.fullmatch(
                    r"word/(?:header|footer)\d+\.xml", item.filename
                )
                or item.filename
                in {
                    "word/footnotes.xml",
                    "word/endnotes.xml",
                    "word/comments.xml",
                }
            ]
        elif suffix == ".pptx":
            selected = [
                item
                for item in infos
                if re.fullmatch(
                    r"ppt/(?:slides/slide|notesSlides/notesSlide|charts/chart)\d+\.xml",
                    item.filename,
                )
            ]

            def _slide_order(item: zipfile.ZipInfo) -> tuple[str, str]:
                match = re.search(r"\d+", item.filename)
                slide_number = match.group() if match is not None else "0"
                return slide_number, item.filename

            selected.sort(key=_slide_order)
        else:
            raise ValueError("Unsupported OOXML file extension")
        output: list[str] = []
        for info in selected:
            if not _safe_zip_member(info.filename):
                continue
            xml = _read_zip_member(archive, info, max_uncompressed_bytes)
            root = _parse_xml(xml)
            texts = [
                node.text.strip()
                for node in root.iter()
                if node.tag.endswith("}t") and node.text and node.text.strip()
            ]
            if texts:
                output.append(f"## {info.filename}\n{' '.join(texts)}")
        if not output:
            raise ValueError("Office document contained no readable text parts")
        return "\n\n".join(output)


async def _extract_text_file(
    name: str,
    raw: bytes,
    *,
    content_type: str,
    encoding: str | None,
    max_archive_entries: int,
    max_archive_uncompressed_bytes: int,
) -> tuple[str, str]:
    suffix = PurePosixPath(name).suffix.lower()
    if suffix in _HTML_SUFFIXES or content_type in {
        "text/html",
        "application/xhtml+xml",
    }:
        text = await html_to_markdown(
            _decode_text(raw, encoding), strip_boilerplate=False
        )
        return text.strip(), "html_extracted"
    if suffix in _PDF_SUFFIXES or content_type == "application/pdf":
        text = await pdf_to_markdown(raw)
        return text.strip(), "pdf_extracted"
    if suffix in _XLSX_SUFFIXES:
        return (
            _xlsx_text(
                raw,
                max_uncompressed_bytes=max_archive_uncompressed_bytes,
                max_entries=max_archive_entries,
            ),
            "spreadsheet_extracted",
        )
    if suffix in _OFFICE_SUFFIXES:
        return (
            _office_text(
                raw,
                suffix=suffix,
                max_uncompressed_bytes=max_archive_uncompressed_bytes,
                max_entries=max_archive_entries,
            ),
            "office_document_extracted",
        )
    if suffix in _ZIP_SUFFIXES or content_type in {
        "application/zip",
        "application/x-zip-compressed",
    }:
        return (
            await _zip_text(
                raw,
                max_entries=max_archive_entries,
                max_uncompressed_bytes=max_archive_uncompressed_bytes,
            ),
            "archive_text_extracted",
        )
    if (
        suffix in _TEXT_SUFFIXES
        or content_type.startswith("text/")
        or "json" in content_type
        or "xml" in content_type
    ):
        text = _decode_text(raw, encoding)
        normalized = text.replace("\r\n", "\n").replace("\r", "\n")
        return normalized.strip(), "text_extracted"
    return "", "metadata_only_binary"


async def _zip_text(
    raw: bytes,
    *,
    max_entries: int,
    max_uncompressed_bytes: int,
) -> str:
    """Extract readable members from an XBRL or other ZIP without writing files."""
    output: list[str] = []
    total_bytes = 0
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        infos = [item for item in archive.infolist() if not item.is_dir()]
        if len(infos) > max_entries:
            raise ValueError("ZIP entry-count limit reached")
        for info in infos:
            if not _safe_zip_member(info.filename):
                continue
            suffix = PurePosixPath(info.filename).suffix.lower()
            if suffix not in _TEXT_SUFFIXES and suffix not in _HTML_SUFFIXES:
                if suffix in _XLSX_SUFFIXES:
                    remaining = max_uncompressed_bytes - total_bytes
                    member = _read_zip_member(archive, info, remaining)
                    total_bytes += len(member)
                    extracted = _xlsx_text(
                        member,
                        max_uncompressed_bytes=remaining,
                        max_entries=max_entries,
                    )
                    output.append(f"## {info.filename}\n{extracted}")
                elif suffix in _OFFICE_SUFFIXES:
                    remaining = max_uncompressed_bytes - total_bytes
                    member = _read_zip_member(archive, info, remaining)
                    total_bytes += len(member)
                    extracted = _office_text(
                        member,
                        suffix=suffix,
                        max_uncompressed_bytes=remaining,
                        max_entries=max_entries,
                    )
                    output.append(f"## {info.filename}\n{extracted}")
                continue
            remaining = max_uncompressed_bytes - total_bytes
            member = _read_zip_member(archive, info, remaining)
            total_bytes += len(member)
            text = _decode_text(member, "utf-8")
            if suffix in _HTML_SUFFIXES:
                text = await html_to_markdown(text, strip_boilerplate=False)
            output.append(f"## {info.filename}\n{text.strip()}")
            if total_bytes >= max_uncompressed_bytes:
                raise ValueError("ZIP uncompressed-byte limit reached")
    return "\n\n".join(output).strip()


async def extract_filing_artifact(
    name: str,
    raw: bytes,
    *,
    content_type: str = "application/octet-stream",
    encoding: str | None = "utf-8",
    max_archive_entries: int = 2_000,
    max_archive_uncompressed_bytes: int = 100_000_000,
) -> tuple[str, str]:
    """Convert one downloaded filing artifact to text, or retain it as metadata-only."""
    try:
        return await _extract_text_file(
            name,
            raw,
            content_type=content_type.lower(),
            encoding=encoding,
            max_archive_entries=max_archive_entries,
            max_archive_uncompressed_bytes=max_archive_uncompressed_bytes,
        )
    except (
        OSError,
        ValueError,
        RuntimeError,
        zipfile.BadZipFile,
        ET.ParseError,
    ) as exc:
        return f"[Extraction failed: {exc}]", "extraction_failed"


__all__ = [
    "SecFilingArchiveEntry",
    "extract_filing_artifact",
    "parse_filing_archive_index",
]
