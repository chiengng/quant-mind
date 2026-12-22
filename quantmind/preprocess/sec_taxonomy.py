"""Conservative XBRL taxonomy schema and linkbase extraction.

This module reads only XML documents supplied by the SEC filing collector.
It does not resolve XML Schema imports/includes, external taxonomies, DTS
cycles, taxonomy validation rules, or accounting meaning.
"""

from __future__ import annotations

import io
import re
from dataclasses import dataclass
from html.parser import HTMLParser
from typing import Mapping
from urllib.parse import unquote, urljoin, urlsplit
from xml.etree import ElementTree as ET

XSD_NS = "http://www.w3.org/2001/XMLSchema"
LINK_NS = "http://www.xbrl.org/2003/linkbase"
XLINK_NS = "http://www.w3.org/1999/xlink"
XBRLI_NS = "http://www.xbrl.org/2003/instance"
XML_NS = "http://www.w3.org/XML/1998/namespace"

_DOCTYPE_OR_ENTITY = re.compile(rb"<!\s*(?:DOCTYPE|ENTITY)\b", re.IGNORECASE)


@dataclass(frozen=True, slots=True)
class TaxonomyConcept:
    """One XML Schema element declaration used as an XBRL concept."""

    name: str
    qname: str
    element_id: str | None
    type_qname: str | None
    substitution_group: str | None
    period_type: str | None
    balance: str | None
    abstract: bool
    nillable: bool
    source_url: str


@dataclass(frozen=True, slots=True)
class TaxonomyRelationship:
    """One source-preserving arc in a presentation, calculation or definition network."""

    network: str
    link_role: str | None
    arcrole: str | None
    arc_name: str
    from_qname: str | None
    to_qname: str | None
    from_href: str | None
    to_href: str | None
    order: str | None
    weight: str | None
    preferred_label: str | None
    use: str | None
    priority: str | None
    closed: str | None
    context_element: str | None
    target_role: str | None
    usable: str | None
    source_url: str


@dataclass(frozen=True, slots=True)
class TaxonomyLabel:
    """A language- and role-qualified label attached to a taxonomy concept."""

    concept_qname: str | None
    concept_href: str | None
    role: str | None
    language: str | None
    text: str
    source_url: str


@dataclass(frozen=True, slots=True)
class TaxonomySchema:
    """Concept declarations and linkbase references from one entry schema."""

    target_namespace: str | None
    concepts: tuple[TaxonomyConcept, ...]
    fragment_map: tuple[tuple[str, str], ...]
    linkbase_refs: tuple[str, ...]
    embedded_relationships: tuple[TaxonomyRelationship, ...]
    embedded_labels: tuple[TaxonomyLabel, ...]
    warnings: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class TaxonomyData:
    """Merged extraction from a bounded set of entry schemas and linkbases."""

    schema_urls: tuple[str, ...]
    concepts: tuple[TaxonomyConcept, ...]
    relationships: tuple[TaxonomyRelationship, ...]
    labels: tuple[TaxonomyLabel, ...]
    warnings: tuple[str, ...]


class _SchemaRefParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.refs: list[str] = []

    def handle_starttag(
        self, tag: str, attrs: list[tuple[str, str | None]]
    ) -> None:
        self._record(tag, attrs)

    def handle_startendtag(
        self, tag: str, attrs: list[tuple[str, str | None]]
    ) -> None:
        self._record(tag, attrs)

    def _record(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag.lower().split(":")[-1] != "schemaref":
            return
        values = {key.lower(): value for key, value in attrs}
        href = values.get("xlink:href") or values.get("href")
        if href:
            self.refs.append(href.strip())


def extract_schema_refs(source: str | bytes) -> tuple[str, ...]:
    """Return unique link:schemaRef href values from filing HTML/XHTML."""
    text = (
        source.decode("utf-8", errors="replace")
        if isinstance(source, bytes)
        else source
    )
    parser = _SchemaRefParser()
    parser.feed(text)
    parser.close()
    return tuple(dict.fromkeys(ref for ref in parser.refs if ref))


def validate_sec_taxonomy_url(url: str, base_url: str) -> str:
    """Require an HTTPS SEC Archives URL in the filing's exact directory.

    Only documents beside the primary filing are permitted. Encoded path
    separators, dot segments, credentials, query strings and non-SEC hosts
    are rejected before a request is made.
    """
    joined = urljoin(base_url, url.strip())
    parsed = urlsplit(joined)
    path = unquote(parsed.path)
    base_path = unquote(urlsplit(base_url).path)
    directory = base_path.rsplit("/", 1)[0] + "/"
    parts = path.split("/")
    if (
        parsed.scheme != "https"
        or parsed.hostname not in {"www.sec.gov", "sec.gov"}
        or parsed.port not in (None, 443)
        or parsed.username is not None
        or parsed.password is not None
        or parsed.query
        or "\\" in path
        or any(ord(char) < 32 for char in path)
        or any(part in {".", ".."} for part in parts)
        or not path.startswith(directory)
        or path.rsplit("/", 1)[0] + "/" != directory
        or not path.startswith("/Archives/edgar/data/")
    ):
        raise ValueError(
            "Taxonomy URL must be an HTTPS SEC Archives document in the "
            "filing's accession directory"
        )
    return parsed._replace(fragment="").geturl()


def _split_tag(tag: str) -> tuple[str | None, str]:
    if tag.startswith("{") and "}" in tag:
        namespace, local = tag[1:].split("}", 1)
        return namespace, local
    return None, tag


def _attr(
    element: ET.Element, local: str, namespace: str = XLINK_NS
) -> str | None:
    value = element.attrib.get(f"{{{namespace}}}{local}")
    if value is None:
        value = element.attrib.get(local)
    return value


def _local_attr(element: ET.Element, local: str) -> str | None:
    for key, value in element.attrib.items():
        if _split_tag(key)[1] == local:
            return value
    return None


def _namespace_map(source: bytes) -> dict[str, str]:
    """Read namespace bindings in scope at the schema document root."""
    namespaces: dict[str, str] = {}
    try:
        for event, item in ET.iterparse(
            io.BytesIO(source), events=("start-ns", "start")
        ):
            if event == "start":
                break
            prefix, uri = item
            namespaces[prefix or ""] = uri
    except ET.ParseError:
        return namespaces
    return namespaces


def _expanded_qname(
    value: str | None,
    namespaces: Mapping[str, str],
    default_namespace: str | None = None,
) -> str | None:
    if not value:
        return None
    lexical = value.strip()
    if ":" in lexical:
        prefix, local = lexical.split(":", 1)
        namespace = namespaces.get(prefix)
        return f"{{{namespace}}}{local}" if namespace else lexical
    namespace = namespaces.get("") or default_namespace
    return f"{{{namespace}}}{lexical}" if namespace else lexical


def _safe_xml_root(
    source: str | bytes,
) -> tuple[ET.Element, bytes, dict[str, str]]:
    raw = source.encode("utf-8") if isinstance(source, str) else source
    if _DOCTYPE_OR_ENTITY.search(raw):
        raise ValueError("DTD and entity declarations are not accepted")
    namespaces = _namespace_map(raw)
    try:
        root = ET.fromstring(raw)
    except ET.ParseError as exc:
        raise ValueError(f"Invalid taxonomy XML: {exc}") from exc
    return root, raw, namespaces


def _fragment_qname(
    href: str | None,
    base_url: str,
    fragment_indexes: Mapping[str, Mapping[str, str]],
) -> str | None:
    if not href:
        return None
    resolved = urljoin(base_url, href)
    parsed = urlsplit(resolved)
    fragment = unquote(parsed.fragment)
    path = unquote(parsed.path)
    return fragment_indexes.get(path, {}).get(fragment)


def _relationship_and_label_data(
    root: ET.Element,
    source_url: str,
    fragment_indexes: Mapping[str, Mapping[str, str]],
) -> tuple[tuple[TaxonomyRelationship, ...], tuple[TaxonomyLabel, ...]]:
    relationships: list[TaxonomyRelationship] = []
    labels: list[TaxonomyLabel] = []
    for extended_link in root.iter():
        namespace, link_name = _split_tag(extended_link.tag)
        if namespace != LINK_NS or not link_name.endswith("Link"):
            continue
        network = link_name.removesuffix("Link").lower()
        link_role = _attr(extended_link, "role")
        locators: dict[str, str] = {}
        resources: dict[str, ET.Element] = {}
        for child in list(extended_link):
            child_ns, child_name = _split_tag(child.tag)
            label = _attr(child, "label")
            if child_ns != LINK_NS or not label:
                continue
            if child_name == "loc":
                href = _attr(child, "href")
                if href:
                    locators[label] = href
            elif child_name in {"label", "reference"}:
                resources[label] = child

        for arc in list(extended_link):
            arc_ns, arc_name = _split_tag(arc.tag)
            if arc_ns != LINK_NS or not arc_name.endswith("Arc"):
                continue
            from_label = _attr(arc, "from")
            to_label = _attr(arc, "to")
            if not from_label or not to_label:
                continue
            from_href = locators.get(from_label)
            to_href = locators.get(to_label)
            from_qname = _fragment_qname(
                from_href, source_url, fragment_indexes
            )
            to_qname = _fragment_qname(to_href, source_url, fragment_indexes)
            if arc_name == "labelArc":
                resource = resources.get(to_label)
                if resource is not None and from_href:
                    text = "".join(resource.itertext()).strip()
                    if text:
                        labels.append(
                            TaxonomyLabel(
                                concept_qname=from_qname,
                                concept_href=from_href,
                                role=_attr(resource, "role"),
                                language=resource.attrib.get(
                                    f"{{{XML_NS}}}lang"
                                ),
                                text=text,
                                source_url=source_url,
                            )
                        )
                continue
            if arc_name not in {
                "presentationArc",
                "calculationArc",
                "definitionArc",
            }:
                continue
            relationships.append(
                TaxonomyRelationship(
                    network=network,
                    link_role=link_role,
                    arcrole=_attr(arc, "arcrole"),
                    arc_name=arc_name,
                    from_qname=from_qname,
                    to_qname=to_qname,
                    from_href=from_href,
                    to_href=to_href,
                    order=arc.attrib.get("order"),
                    weight=arc.attrib.get("weight"),
                    preferred_label=arc.attrib.get("preferredLabel"),
                    use=arc.attrib.get("use"),
                    priority=arc.attrib.get("priority"),
                    closed=_local_attr(arc, "closed"),
                    context_element=_local_attr(arc, "contextElement"),
                    target_role=_local_attr(arc, "targetRole"),
                    usable=_local_attr(arc, "usable"),
                    source_url=source_url,
                )
            )
    return tuple(relationships), tuple(labels)


def parse_taxonomy_schema(
    source: str | bytes, *, source_url: str
) -> TaxonomySchema:
    """Parse XSD concepts, local linkbase refs and embedded linkbases.

    QName-valued attributes are expanded when their namespace prefix is
    declared in the schema. Unknown prefixes are retained lexically.
    """
    root, _, namespaces = _safe_xml_root(source)
    target_namespace = root.attrib.get("targetNamespace")
    fragment_map: dict[str, str] = {}
    concepts: list[TaxonomyConcept] = []
    linkbase_refs: list[str] = []
    warnings: list[str] = []
    # Only direct xs:schema children are global element declarations and
    # therefore taxonomy concepts; local elements inside complex types are
    # not independently addressable XBRL concepts.
    for element in list(root):
        namespace, local = _split_tag(element.tag)
        if namespace != XSD_NS or local != "element":
            continue
        name = element.attrib.get("name")
        if not name:
            continue
        qname = f"{{{target_namespace}}}{name}" if target_namespace else name
        element_id = element.attrib.get("id")
        concept = TaxonomyConcept(
            name=name,
            qname=qname,
            element_id=element_id,
            type_qname=_expanded_qname(
                element.attrib.get("type"), namespaces, target_namespace
            ),
            substitution_group=_expanded_qname(
                element.attrib.get("substitutionGroup"),
                namespaces,
                target_namespace,
            ),
            period_type=element.attrib.get(f"{{{XBRLI_NS}}}periodType"),
            balance=element.attrib.get(f"{{{XBRLI_NS}}}balance"),
            abstract=element.attrib.get("abstract", "false").lower()
            in {"true", "1"},
            nillable=element.attrib.get("nillable", "false").lower()
            in {"true", "1"},
            source_url=source_url,
        )
        concepts.append(concept)
        fragment_map[name] = qname
        if element_id:
            fragment_map[element_id] = qname

    for element in root.iter():
        namespace, local = _split_tag(element.tag)
        if namespace == LINK_NS and local == "linkbaseRef":
            href = _attr(element, "href")
            if href:
                linkbase_refs.append(href)

    indexes = {unquote(urlsplit(source_url).path): fragment_map}
    embedded_relationships, embedded_labels = _relationship_and_label_data(
        root, source_url, indexes
    )
    if not concepts:
        warnings.append(
            "Taxonomy schema contained no named element declarations."
        )
    return TaxonomySchema(
        target_namespace=target_namespace,
        concepts=tuple(concepts),
        fragment_map=tuple(fragment_map.items()),
        linkbase_refs=tuple(dict.fromkeys(linkbase_refs)),
        embedded_relationships=embedded_relationships,
        embedded_labels=embedded_labels,
        warnings=tuple(warnings),
    )


def parse_taxonomy_linkbase(
    source: str | bytes,
    *,
    source_url: str,
    schemas: Mapping[str, Mapping[str, str]] | None = None,
) -> tuple[tuple[TaxonomyRelationship, ...], tuple[TaxonomyLabel, ...]]:
    """Extract presentation, calculation, definition arcs and labels."""
    root, _, _ = _safe_xml_root(source)
    indexes = {
        unquote(urlsplit(url).path): fragments
        for url, fragments in (schemas or {}).items()
    }
    return _relationship_and_label_data(root, source_url, indexes)


__all__ = [
    "TaxonomyConcept",
    "TaxonomyData",
    "TaxonomyLabel",
    "TaxonomyRelationship",
    "TaxonomySchema",
    "extract_schema_refs",
    "parse_taxonomy_linkbase",
    "parse_taxonomy_schema",
    "validate_sec_taxonomy_url",
]
