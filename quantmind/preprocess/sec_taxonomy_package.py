"""Safe extraction and URI resolution for XBRL Taxonomy Packages."""

from __future__ import annotations

import hashlib
import io
import posixpath
import re
import stat
import zipfile
from dataclasses import dataclass
from urllib.parse import unquote, urljoin
from xml.etree import ElementTree as ET

CATALOG_NS = "urn:oasis:names:tc:entity:xmlns:xml:catalog"
TAXONOMY_PACKAGE_NS = "http://xbrl.org/2016/taxonomy-package"
XML_NS = "http://www.w3.org/XML/1998/namespace"
_DTD_OR_ENTITY = re.compile(rb"<!\s*(?:DOCTYPE|ENTITY)\b", re.IGNORECASE)
_MAX_CATALOG_BYTES = 2_000_000


@dataclass(frozen=True, slots=True)
class TaxonomyPackageRewrite:
    """One XML Catalog URI or system rewrite rule."""

    kind: str
    start: str
    rewrite_prefix: str
    attributes: tuple[tuple[str, str], ...]


@dataclass(frozen=True, slots=True)
class TaxonomyPackageExactMapping:
    """One exact XML Catalog URI or system mapping."""

    kind: str
    name: str
    target: str
    attributes: tuple[tuple[str, str], ...]


@dataclass(frozen=True, slots=True)
class TaxonomyPackageEntryPoint:
    """A taxonomy package entry point and its schema document references."""

    name: str | None
    description: str | None
    documents: tuple[str, ...]
    attributes: tuple[tuple[str, str], ...]


@dataclass(frozen=True, slots=True)
class TaxonomyPackageDocument:
    """One safe package member with original bytes and SHA-256 provenance."""

    path: str
    size: int
    sha256: str
    content: bytes


@dataclass(frozen=True, slots=True)
class TaxonomyPackageData:
    """Metadata, catalog remappings and bounded documents from one ZIP."""

    package_sha256: str
    package_size: int
    identifier: str | None
    name: str | None
    description: str | None
    version: str | None
    publisher: str | None
    publisher_url: str | None
    publisher_country: str | None
    publication_date: str | None
    entry_points: tuple[TaxonomyPackageEntryPoint, ...]
    rewrite_rules: tuple[TaxonomyPackageRewrite, ...]
    exact_mappings: tuple[TaxonomyPackageExactMapping, ...]
    documents: tuple[TaxonomyPackageDocument, ...]
    catalog_attributes: tuple[tuple[str, str], ...]
    metadata_attributes: tuple[tuple[str, str], ...]
    warnings: tuple[str, ...]


def _safe_package_path(value: str) -> str | None:
    candidate = unquote(value).replace("\\", "/")
    if (
        not candidate
        or candidate.startswith("/")
        or re.match(r"^[A-Za-z]:", candidate)
        or "\x00" in candidate
        or "?" in candidate
        or "#" in candidate
    ):
        return None
    normalized = posixpath.normpath(candidate)
    if normalized in {"", ".", ".."} or normalized.startswith("../"):
        return None
    if any(part in {"", ".", ".."} for part in candidate.split("/")):
        return None
    return normalized


def _safe_xml(raw: bytes, *, source: str) -> ET.Element:
    if len(raw) > _MAX_CATALOG_BYTES:
        raise ValueError(f"{source} exceeds the catalog XML size limit.")
    if _DTD_OR_ENTITY.search(raw):
        raise ValueError(f"{source} contains a prohibited DTD or entity declaration.")
    try:
        return ET.fromstring(raw)
    except ET.ParseError as exc:
        raise ValueError(f"{source} is not valid XML: {exc}") from exc


def _text_child(parent: ET.Element, namespace: str, name: str) -> str | None:
    node = parent.find(f"{{{namespace}}}{name}")
    if node is None:
        return None
    value = "".join(node.itertext()).strip()
    return value or None


def _catalog_rules(
    raw: bytes,
) -> tuple[
    tuple[TaxonomyPackageRewrite, ...],
    tuple[TaxonomyPackageExactMapping, ...],
    tuple[tuple[str, str], ...],
]:
    root = _safe_xml(raw, source="META-INF/catalog.xml")
    namespace, _ = (
        root.tag[1:].split("}", 1) if root.tag.startswith("{") else ("", root.tag)
    )
    if namespace != CATALOG_NS:
        raise ValueError("META-INF/catalog.xml has an unexpected XML Catalog namespace.")
    rewrites: list[TaxonomyPackageRewrite] = []
    mappings: list[TaxonomyPackageExactMapping] = []
    warnings: list[str] = []
    for element in root.iter():
        kind = element.tag.rsplit("}", 1)[-1]
        if kind in {"rewriteURI", "rewriteSystem"}:
            start_name = "uriStartString" if kind == "rewriteURI" else "systemIdStartString"
            prefix = element.attrib.get("rewritePrefix")
            start = element.attrib.get(start_name)
            if not start or not prefix:
                warnings.append(f"Ignored incomplete XML Catalog rule {kind}.")
                continue
            safe_prefix = _safe_package_path(prefix.rstrip("/"))
            if safe_prefix is None:
                warnings.append(f"Ignored unsafe rewritePrefix {prefix!r}.")
                continue
            rewrites.append(
                TaxonomyPackageRewrite(
                    kind="uri" if kind == "rewriteURI" else "system",
                    start=start,
                    rewrite_prefix=safe_prefix.rstrip("/") + "/",
                    attributes=tuple(sorted(element.attrib.items())),
                )
            )
        elif kind in {"uri", "system"}:
            name = element.attrib.get("name" if kind == "uri" else "systemId")
            target = element.attrib.get("uri")
            safe_target = _safe_package_path(target or "")
            if not name or safe_target is None:
                warnings.append(f"Ignored incomplete or unsafe XML Catalog {kind} mapping.")
                continue
            mappings.append(
                TaxonomyPackageExactMapping(
                    kind=kind,
                    name=name,
                    target=safe_target,
                    attributes=tuple(sorted(element.attrib.items())),
                )
            )
        elif kind not in {
            "catalog",
            "group",
            "public",
            "delegateURI",
            "delegateSystem",
            "nextCatalog",
            "rewriteURI",
            "rewriteSystem",
            "uri",
            "system",
        }:
            continue
        elif kind in {"delegateURI", "delegateSystem", "nextCatalog", "public"}:
            warnings.append(
                f"XML Catalog rule {kind} is preserved in catalog attributes only; "
                "delegation/nextCatalog resolution is not applied."
            )
    return tuple(rewrites), tuple(mappings), tuple(dict.fromkeys(warnings))


def _package_metadata(
    raw: bytes,
) -> tuple[
    dict[str, str | None],
    tuple[TaxonomyPackageEntryPoint, ...],
    tuple[tuple[str, str], ...],
]:
    root = _safe_xml(raw, source="META-INF/taxonomyPackage.xml")
    namespace = root.tag[1:].split("}", 1)[0] if root.tag.startswith("{") else ""
    if namespace != TAXONOMY_PACKAGE_NS:
        raise ValueError(
            "META-INF/taxonomyPackage.xml has an unexpected namespace."
        )

    metadata: dict[str, str | None] = {
        "identifier": _text_child(root, TAXONOMY_PACKAGE_NS, "identifier"),
        "name": _text_child(root, TAXONOMY_PACKAGE_NS, "name"),
        "description": _text_child(root, TAXONOMY_PACKAGE_NS, "description"),
        "version": _text_child(root, TAXONOMY_PACKAGE_NS, "version"),
        "publisher": _text_child(root, TAXONOMY_PACKAGE_NS, "publisher"),
        "publisher_url": _text_child(root, TAXONOMY_PACKAGE_NS, "publisherURL"),
        "publisher_country": _text_child(
            root, TAXONOMY_PACKAGE_NS, "publisherCountry"
        ),
        "publication_date": _text_child(
            root, TAXONOMY_PACKAGE_NS, "publicationDate"
        ),
    }
    entry_points: list[TaxonomyPackageEntryPoint] = []
    entry_container = root.find(f"{{{TAXONOMY_PACKAGE_NS}}}entryPoints")
    if entry_container is not None:
        for entry in entry_container.findall(
            f"{{{TAXONOMY_PACKAGE_NS}}}entryPoint"
        ):
            documents = tuple(
                href
                for item in entry.findall(
                    f"{{{TAXONOMY_PACKAGE_NS}}}entryPointDocument"
                )
                if (href := item.attrib.get("href")) is not None
            )
            entry_points.append(
                TaxonomyPackageEntryPoint(
                    name=_text_child(entry, TAXONOMY_PACKAGE_NS, "name"),
                    description=_text_child(
                        entry, TAXONOMY_PACKAGE_NS, "description"
                    ),
                    documents=documents,
                    attributes=tuple(sorted(entry.attrib.items())),
                )
            )
    return (
        metadata,
        tuple(entry_points),
        tuple(sorted(root.attrib.items())),
    )


def parse_taxonomy_package(
    archive_bytes: bytes,
    *,
    max_entries: int = 2_000,
    max_uncompressed_bytes: int = 150_000_000,
    max_document_bytes: int = 25_000_000,
    max_documents: int = 1_000,
) -> TaxonomyPackageData:
    """Parse a taxonomy package ZIP without writing members to disk."""
    if min(
        max_entries,
        max_uncompressed_bytes,
        max_document_bytes,
        max_documents,
    ) < 1:
        raise ValueError("Taxonomy package limits must be positive.")
    package_hash = hashlib.sha256(archive_bytes).hexdigest()
    try:
        archive = zipfile.ZipFile(io.BytesIO(archive_bytes))
    except (OSError, zipfile.BadZipFile) as exc:
        raise ValueError(f"Invalid taxonomy package ZIP: {exc}") from exc

    warnings: list[str] = []
    documents: list[TaxonomyPackageDocument] = []
    seen_paths: set[str] = set()
    catalog_raw: bytes | None = None
    metadata_raw: bytes | None = None
    total_size = 0

    with archive:
        infos = [info for info in archive.infolist() if not info.is_dir()]
        if len(infos) > max_entries:
            raise ValueError(
                f"Taxonomy package entry-count limit exceeded ({len(infos)} > {max_entries})."
            )
        safe_infos: list[zipfile.ZipInfo] = []
        for info in infos:
            path = _safe_package_path(info.filename)
            if path is None:
                warnings.append(
                    f"Skipped unsafe taxonomy package member {info.filename!r}."
                )
                continue
            if path in seen_paths:
                warnings.append(
                    f"Skipped duplicate taxonomy package member {path!r}."
                )
                continue
            seen_paths.add(path)
            mode = info.external_attr >> 16
            if stat.S_ISLNK(mode):
                warnings.append(
                    f"Skipped symbolic-link taxonomy package member {path!r}."
                )
                continue
            total_size += info.file_size
            safe_infos.append(info)
        if total_size > max_uncompressed_bytes:
            raise ValueError(
                "Taxonomy package members exceed the uncompressed-byte limit."
            )

        for info in safe_infos:
            path = _safe_package_path(info.filename)
            if path is None:
                continue
            if info.file_size > max_document_bytes:
                warnings.append(
                    f"Skipped oversized taxonomy package member {path!r}."
                )
                continue
            try:
                with archive.open(info) as stream:
                    raw = stream.read(info.file_size + 1)
            except (OSError, RuntimeError, zipfile.BadZipFile) as exc:
                warnings.append(
                    f"Could not read taxonomy package member {path!r}: {exc}"
                )
                continue
            if len(raw) != info.file_size:
                warnings.append(
                    f"Taxonomy package member {path!r} did not match its declared size."
                )
                continue
            if path.lower() == "meta-inf/catalog.xml":
                catalog_raw = raw
            if path.lower() == "meta-inf/taxonomypackage.xml":
                metadata_raw = raw

            suffix = posixpath.splitext(path)[1].lower()
            if suffix not in {".xsd", ".xml", ".xbrl", ".json", ".txt"}:
                continue
            if len(documents) >= max_documents:
                warnings.append(
                    "Taxonomy package document limit reached; remaining "
                    "documents were not retained."
                )
                continue
            documents.append(
                TaxonomyPackageDocument(
                    path=path,
                    size=len(raw),
                    sha256=hashlib.sha256(raw).hexdigest(),
                    content=raw,
                )
            )

    if catalog_raw is None:
        raise ValueError("Taxonomy package is missing META-INF/catalog.xml.")
    if metadata_raw is None:
        warnings.append(
            "Taxonomy package is missing META-INF/taxonomyPackage.xml metadata."
        )
        metadata: dict[str, str | None] = {
            key: None
            for key in (
                "identifier",
                "name",
                "description",
                "version",
                "publisher",
                "publisher_url",
                "publisher_country",
                "publication_date",
            )
        }
        entry_points: tuple[TaxonomyPackageEntryPoint, ...] = ()
        metadata_attributes: tuple[tuple[str, str], ...] = ()
    else:
        metadata, entry_points, metadata_attributes = _package_metadata(
            metadata_raw
        )

    rewrites, mappings, catalog_warnings = _catalog_rules(catalog_raw)
    warnings.extend(catalog_warnings)

    paths = {document.path for document in documents}
    for entry_point in entry_points:
        for document_ref in entry_point.documents:
            safe_ref = _safe_package_path(document_ref)
            if safe_ref is None:
                warnings.append(
                    f"Entry point contains an unsafe document reference {document_ref!r}."
                )
            elif safe_ref not in paths:
                warnings.append(
                    f"Entry point document {document_ref!r} is not retained in the package document set."
                )

    return TaxonomyPackageData(
        package_sha256=package_hash,
        package_size=len(archive_bytes),
        identifier=metadata["identifier"],
        name=metadata["name"],
        description=metadata["description"],
        version=metadata["version"],
        publisher=metadata["publisher"],
        publisher_url=metadata["publisher_url"],
        publisher_country=metadata["publisher_country"],
        publication_date=metadata["publication_date"],
        entry_points=entry_points,
        rewrite_rules=rewrites,
        exact_mappings=mappings,
        documents=tuple(documents),
        catalog_attributes=tuple(sorted(_safe_xml(
            catalog_raw, source="META-INF/catalog.xml"
        ).attrib.items())),
        metadata_attributes=metadata_attributes,
        warnings=tuple(dict.fromkeys(warnings)),
    )


def resolve_taxonomy_package_uri(
    uri: str,
    package: TaxonomyPackageData,
    *,
    kind: str = "uri",
) -> str | None:
    """Resolve a URI/system identifier to a package-relative document path."""
    exact_kind = "uri" if kind == "uri" else "system"
    exact = [
        item for item in package.exact_mappings
        if item.kind == exact_kind and item.name == uri
    ]
    if exact:
        return exact[0].target
    rules = sorted(
        (
            item for item in package.rewrite_rules
            if item.kind == exact_kind and uri.startswith(item.start)
        ),
        key=lambda item: len(item.start),
        reverse=True,
    )
    for rule in rules:
        suffix = uri[len(rule.start):]
        candidate = _safe_package_path(rule.rewrite_prefix + suffix)
        if candidate is not None:
            return candidate
    return None


def get_taxonomy_package_document(
    package: TaxonomyPackageData, path: str
) -> TaxonomyPackageDocument | None:
    """Return a retained package document by safe relative path."""
    safe_path = _safe_package_path(path)
    if safe_path is None:
        return None
    return next(
        (document for document in package.documents if document.path == safe_path),
        None,
    )


__all__ = [
    "TaxonomyPackageData",
    "TaxonomyPackageDocument",
    "TaxonomyPackageEntryPoint",
    "TaxonomyPackageExactMapping",
    "TaxonomyPackageRewrite",
    "get_taxonomy_package_document",
    "parse_taxonomy_package",
    "resolve_taxonomy_package_uri",
]
