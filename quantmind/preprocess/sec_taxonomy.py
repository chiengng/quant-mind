"""Conservative XBRL taxonomy and DTS extraction.

Parses retrieved schemas/linkbases and derives dimensional relationship sets.
This is not a validating XBRL processor or an accounting interpretation layer.
"""

from __future__ import annotations

import io
import re
from collections import defaultdict
from dataclasses import dataclass
from html.parser import HTMLParser
from typing import Mapping
from urllib.parse import unquote, urljoin, urlsplit, urlunsplit
from xml.etree import ElementTree as ET

XSD_NS = "http://www.w3.org/2001/XMLSchema"
LINK_NS = "http://www.xbrl.org/2003/linkbase"
XLINK_NS = "http://www.w3.org/1999/xlink"
XBRLI_NS = "http://www.xbrl.org/2003/instance"
XBRLDT_NS = "http://xbrl.org/2005/xbrldt"
XML_NS = "http://www.w3.org/XML/1998/namespace"
DOCTYPE_OR_ENTITY = re.compile(rb"<!\s*(?:DOCTYPE|ENTITY)\b", re.IGNORECASE)
SEC_HOSTS = {"www.sec.gov", "sec.gov"}
STANDARD_PATHS = {
    "xbrl.fasb.org": ("/us-gaap/", "/srt/", "/dqcrules/"),
    "xbrl.sec.gov": (
        "/dei/",
        "/country/",
        "/currency/",
        "/exch/",
        "/naics/",
        "/sic/",
        "/stpr/",
        "/rr/",
    ),
    "www.xbrl.org": (
        "/2003/",
        "/2005/",
        "/2006/",
        "/dtr/",
        "/lrr/",
        "/utr/",
    ),
    "xbrl.org": (
        "/2003/",
        "/2005/",
        "/2006/",
        "/dtr/",
        "/lrr/",
        "/utr/",
    ),
    "xbrl.ifrs.org": ("/taxonomy/",),
}
DIMENSION_ARCROLES = {
    "http://xbrl.org/int/dim/arcrole/all",
    "http://xbrl.org/int/dim/arcrole/notAll",
    "http://xbrl.org/int/dim/arcrole/hypercube-dimension",
    "http://xbrl.org/int/dim/arcrole/dimension-domain",
    "http://xbrl.org/int/dim/arcrole/domain-member",
    "http://xbrl.org/int/dim/arcrole/dimension-default",
}


@dataclass(frozen=True, slots=True)
class TaxonomyConcept:
    """One global XML Schema element declaration used as an XBRL concept."""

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
    typed_domain_ref: str | None = None
    attributes: tuple[tuple[str, str], ...] = ()


@dataclass(frozen=True, slots=True)
class TaxonomyDtsReference:
    """One schema or linkbase reference discovered in the DTS."""

    kind: str
    href: str
    source_url: str
    namespace: str | None = None


@dataclass(frozen=True, slots=True)
class TaxonomyRelationship:
    """One source-preserving arc in an XBRL relationship network."""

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
    attributes: tuple[tuple[str, str], ...] = ()


@dataclass(frozen=True, slots=True)
class TaxonomyLabel:
    """A language- and role-qualified label attached to a taxonomy concept."""

    concept_qname: str | None
    concept_href: str | None
    role: str | None
    language: str | None
    text: str
    source_url: str
    attributes: tuple[tuple[str, str], ...] = ()
    link_role: str | None = None
    arcrole: str | None = None
    order: str | None = None
    arc_attributes: tuple[tuple[str, str], ...] = ()


@dataclass(frozen=True, slots=True)
class TaxonomyRoleDefinition:
    """A taxonomy-defined XBRL extended-link role declaration."""

    role_uri: str
    definition: str | None
    used_on: tuple[str, ...]
    element_id: str | None
    source_url: str
    attributes: tuple[tuple[str, str], ...] = ()


@dataclass(frozen=True, slots=True)
class TaxonomyArcroleDefinition:
    """A taxonomy-defined XBRL arcrole declaration."""

    arcrole_uri: str
    definition: str | None
    cycles_allowed: str | None
    used_on: tuple[str, ...]
    element_id: str | None
    source_url: str
    attributes: tuple[tuple[str, str], ...] = ()


@dataclass(frozen=True, slots=True)
class TaxonomyReference:
    """A source reference resource attached to a taxonomy concept."""

    concept_qname: str | None
    concept_href: str | None
    role: str | None
    language: str | None
    parts: tuple[tuple[str, str], ...]
    source_url: str
    attributes: tuple[tuple[str, str], ...] = ()
    link_role: str | None = None
    arcrole: str | None = None
    order: str | None = None
    part_attributes: tuple[
        tuple[str, tuple[tuple[str, str], ...]], ...
    ] = ()
    arc_attributes: tuple[tuple[str, str], ...] = ()


@dataclass(frozen=True, slots=True)
class TaxonomySchema:
    """Concept declarations and references from one taxonomy schema."""

    target_namespace: str | None
    concepts: tuple[TaxonomyConcept, ...]
    fragment_map: tuple[tuple[str, str], ...]
    linkbase_refs: tuple[str, ...]
    schema_references: tuple[TaxonomyDtsReference, ...]
    embedded_relationships: tuple[TaxonomyRelationship, ...]
    embedded_labels: tuple[TaxonomyLabel, ...]
    warnings: tuple[str, ...]
    role_definitions: tuple[TaxonomyRoleDefinition, ...] = ()
    arcrole_definitions: tuple[TaxonomyArcroleDefinition, ...] = ()


@dataclass(frozen=True, slots=True)
class TaxonomyDimensionMember:
    """A domain member in a dimensional domain-member network."""

    qname: str
    usable: bool
    order: str | None
    link_role: str | None


@dataclass(frozen=True, slots=True)
class TaxonomyDimension:
    """An explicit or typed dimension participating in a hypercube."""

    qname: str
    dimension_type: str
    domain_qname: str | None
    default_member_qname: str | None
    members: tuple[TaxonomyDimensionMember, ...]
    complete: bool
    warnings: tuple[str, ...]
    typed_domain_ref: str | None = None


@dataclass(frozen=True, slots=True)
class TaxonomyDimensionalRelationshipSet:
    """A primary-item-to-hypercube relationship set with traversed dimensions."""

    primary_item_qname: str
    hypercube_qname: str
    link_role: str | None
    arcrole: str | None
    closed: bool | None
    context_element: str | None
    dimensions: tuple[TaxonomyDimension, ...]
    complete: bool
    warnings: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class TaxonomyRelationshipNetwork:
    """Effective relationships grouped by taxonomy network and extended role."""

    network: str
    link_role: str | None
    arcrole: str | None
    relationships: tuple[TaxonomyRelationship, ...]
    roots: tuple[str, ...]
    cycles: tuple[tuple[str, ...], ...]
    complete: bool
    warnings: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class TaxonomyData:
    """Merged extraction from a bounded set of entry schemas and linkbases."""

    schema_urls: tuple[str, ...]
    concepts: tuple[TaxonomyConcept, ...]
    relationships: tuple[TaxonomyRelationship, ...]
    labels: tuple[TaxonomyLabel, ...]
    warnings: tuple[str, ...]
    entry_schema_urls: tuple[str, ...] = ()
    linkbase_urls: tuple[str, ...] = ()
    unresolved_references: tuple[TaxonomyDtsReference, ...] = ()
    dimensional_relationship_sets: tuple[
        TaxonomyDimensionalRelationshipSet, ...
    ] = ()
    role_definitions: tuple[TaxonomyRoleDefinition, ...] = ()
    arcrole_definitions: tuple[TaxonomyArcroleDefinition, ...] = ()
    references: tuple[TaxonomyReference, ...] = ()
    relationship_networks: tuple[TaxonomyRelationshipNetwork, ...] = ()


class _SchemaRefParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.refs: list[str] = []
        self.linkbase_refs: list[str] = []

    def handle_starttag(self, tag, attrs) -> None:
        self._record(tag, attrs)

    def handle_startendtag(self, tag, attrs) -> None:
        self._record(tag, attrs)

    def _record(self, tag, attrs) -> None:
        local_name = tag.lower().split(":")[-1]
        if local_name not in {"schemaref", "linkbaseref"}:
            return
        values = {key.lower(): value for key, value in attrs}
        href = values.get("xlink:href") or values.get("href")
        if href:
            if local_name == "schemaref":
                self.refs.append(href.strip())
            else:
                self.linkbase_refs.append(href.strip())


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


def _decoded_path(url: str) -> str:
    return unquote(urlsplit(url).path)


def _document_key(url: str) -> str:
    """Return an origin-sensitive canonical key without a fragment."""
    try:
        parsed = urlsplit(url)
        host = (parsed.hostname or "").lower()
        port = parsed.port
    except ValueError:
        return ""
    netloc = host if port in (None, 443) else f"{host}:{port}"
    return urlunsplit(("https", netloc, _decoded_path(url), "", ""))


def _url_parts(url: str) -> tuple[str, str, str]:
    try:
        parsed = urlsplit(url)
        host = (parsed.hostname or "").lower()
        port = parsed.port
    except ValueError as exc:
        raise ValueError(
            "Taxonomy URL contains invalid authority syntax"
        ) from exc
    path = _decoded_path(url)
    if (
        parsed.scheme.lower() not in {"https", "http"}
        or not host
        or parsed.username is not None
        or parsed.password is not None
        or port not in (None, 80, 443)
        or parsed.query
        or "\\" in path
        or any(ord(char) < 32 for char in path)
        or any(part in {".", ".."} for part in path.split("/"))
    ):
        raise ValueError("Taxonomy URL contains disallowed URL components")
    return host, path, parsed.scheme.lower()


def validate_taxonomy_url(url: str, base_url: str, filing_url: str) -> str:
    """Allow SEC accession files and a narrow standard-taxonomy host/path set.

    Relative references resolve against the document containing the reference.
    HTTP is upgraded to HTTPS only for the allowlisted standard taxonomy hosts.
    """
    joined = urljoin(base_url, url.strip())
    host, path, scheme = _url_parts(joined)
    _, filing_path, _ = _url_parts(filing_url)
    filing_directory = filing_path.rsplit("/", 1)[0] + "/"
    if (
        host in SEC_HOSTS
        and scheme == "https"
        and path.startswith("/Archives/edgar/data/")
        and path.startswith(filing_directory)
        and path.rsplit("/", 1)[0] + "/" == filing_directory
    ):
        suffix = path.rsplit(".", 1)[-1].lower() if "." in path else ""
        if suffix not in {"xsd", "xml"}:
            raise ValueError(
                "SEC taxonomy URL must reference an XSD or XML file"
            )
        return urlunsplit(("https", host, path, "", ""))

    prefixes = STANDARD_PATHS.get(host, ())
    if prefixes and any(path.startswith(prefix) for prefix in prefixes):
        suffix = path.rsplit(".", 1)[-1].lower() if "." in path else ""
        if suffix not in {"xsd", "xml"}:
            raise ValueError(
                "Standard taxonomy URL must reference an XSD or XML file"
            )
        return urlunsplit(("https", host, path, "", ""))

    raise ValueError(
        "Taxonomy dependency must be in the filing accession directory or "
        "an allowlisted standard taxonomy path"
    )


def validate_sec_taxonomy_url(url: str, base_url: str) -> str:
    """Require an HTTPS SEC Archives URL beside the primary filing."""
    validated = validate_taxonomy_url(url, base_url, base_url)
    if (urlsplit(validated).hostname or "").lower() not in SEC_HOSTS:
        raise ValueError("Taxonomy URL must be an SEC Archives document")
    return validated


def _split_tag(tag: str) -> tuple[str | None, str]:
    if tag.startswith("{") and "}" in tag:
        namespace, local = tag[1:].split("}", 1)
        return namespace, local
    return None, tag


def _attr(
    element: ET.Element, local: str, namespace: str = XLINK_NS
) -> str | None:
    value = element.attrib.get(f"{{{namespace}}}{local}")
    return value if value is not None else element.attrib.get(local)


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
    if DOCTYPE_OR_ENTITY.search(raw):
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
    try:
        resolved = urljoin(base_url, href)
        fragment = unquote(urlsplit(resolved).fragment)
        return fragment_indexes.get(_document_key(resolved), {}).get(fragment)
    except ValueError:
        return None


def _relationship_and_label_data(
    root: ET.Element,
    source_url: str,
    fragment_indexes: Mapping[str, Mapping[str, str]],
) -> tuple[tuple[TaxonomyRelationship, ...], tuple[TaxonomyLabel, ...]]:
    """Extract standard and generic XLink relationships and taxonomy labels."""
    relationships: list[TaxonomyRelationship] = []
    labels: list[TaxonomyLabel] = []
    for extended_link in root.iter():
        _, link_name = _split_tag(extended_link.tag)
        if (
            _attr(extended_link, "type") != "extended"
            and not (
                _split_tag(extended_link.tag)[0] == LINK_NS
                and link_name.endswith("Link")
            )
        ):
            continue
        network = link_name.removesuffix("Link").lower()
        link_role = _attr(extended_link, "role")
        locators: dict[str, str] = {}
        resources: dict[str, ET.Element] = {}
        for child in list(extended_link):
            label = _attr(child, "label")
            if not label:
                continue
            _, child_name = _split_tag(child.tag)
            xlink_type = _attr(child, "type")
            if xlink_type == "locator" or (
                _split_tag(child.tag)[0] == LINK_NS and child_name == "loc"
            ):
                href = _attr(child, "href")
                if href:
                    locators[label] = href
            elif xlink_type == "resource" or (
                _split_tag(child.tag)[0] == LINK_NS
                and child_name in {"label", "reference"}
            ):
                resources[label] = child
        for arc in list(extended_link):
            _, arc_name = _split_tag(arc.tag)
            xlink_type = _attr(arc, "type")
            if xlink_type != "arc" and not (
                _split_tag(arc.tag)[0] == LINK_NS
                and arc_name.endswith("Arc")
            ):
                continue
            from_label, to_label = _attr(arc, "from"), _attr(arc, "to")
            if not from_label or not to_label:
                continue
            from_href, to_href = (
                locators.get(from_label),
                locators.get(to_label),
            )
            from_qname = _fragment_qname(
                from_href, source_url, fragment_indexes
            )
            to_qname = _fragment_qname(to_href, source_url, fragment_indexes)
            if arc_name == "labelArc":
                resource = resources.get(to_label)
                text_value = (
                    "".join(resource.itertext()).strip()
                    if resource is not None
                    else ""
                )
                if text_value and from_href and resource is not None:
                    labels.append(
                        TaxonomyLabel(
                            from_qname,
                            from_href,
                            _attr(resource, "role"),
                            resource.attrib.get(f"{{{XML_NS}}}lang"),
                            text_value,
                            source_url,
                            tuple(sorted(resource.attrib.items())),
                            link_role,
                            _attr(arc, "arcrole"),
                            arc.attrib.get("order"),
                            tuple(sorted(arc.attrib.items())),
                        )
                    )
                continue
            if arc_name == "referenceArc":
                continue
            relationships.append(
                TaxonomyRelationship(
                    network,
                    link_role,
                    _attr(arc, "arcrole"),
                    arc_name,
                    from_qname,
                    to_qname,
                    from_href,
                    to_href,
                    arc.attrib.get("order"),
                    arc.attrib.get("weight"),
                    arc.attrib.get("preferredLabel"),
                    arc.attrib.get("use"),
                    arc.attrib.get("priority"),
                    _local_attr(arc, "closed"),
                    _local_attr(arc, "contextElement"),
                    _local_attr(arc, "targetRole"),
                    _local_attr(arc, "usable"),
                    source_url,
                    tuple(sorted(arc.attrib.items())),
                )
            )
    return tuple(relationships), tuple(labels)


def extract_linkbase_refs(source: str | bytes) -> tuple[str, ...]:
    """Return unique link:linkbaseRef hrefs from an XBRL instance/Inline filing."""
    text = (
        source.decode("utf-8", errors="replace")
        if isinstance(source, bytes)
        else source
    )
    parser = _SchemaRefParser()
    parser.feed(text)
    parser.close()
    return tuple(dict.fromkeys(parser.linkbase_refs))


def extract_taxonomy_schema_references(
    source: str | bytes, *, source_url: str
) -> tuple[TaxonomyDtsReference, ...]:
    """Extract XML Schema imports/includes/redefines and linkbase references."""
    root, _, _ = _safe_xml_root(source)
    references: list[TaxonomyDtsReference] = []
    for element in root.iter():
        namespace, local = _split_tag(element.tag)
        if namespace == XSD_NS and local in {"import", "include", "redefine"}:
            location = element.attrib.get("schemaLocation")
            references.append(
                TaxonomyDtsReference(
                    (
                        f"schema_{local}"
                        if location
                        else f"schema_{local}_missing_location"
                    ),
                    location or "",
                    source_url,
                    element.attrib.get("namespace"),
                )
            )
        elif namespace == LINK_NS and local == "linkbaseRef":
            href = _attr(element, "href")
            if href:
                references.append(
                    TaxonomyDtsReference("linkbase_ref", href, source_url)
                )
    return tuple(references)


def extract_taxonomy_linkbase_references(
    source: str | bytes, *, source_url: str
) -> tuple[TaxonomyDtsReference, ...]:
    """Extract linkbase locator, roleRef, arcroleRef and linkbaseRef dependencies."""
    root, _, _ = _safe_xml_root(source)
    references: list[TaxonomyDtsReference] = []
    for element in root.iter():
        namespace, local = _split_tag(element.tag)
        if namespace == LINK_NS and local in {
            "loc",
            "roleRef",
            "arcroleRef",
            "linkbaseRef",
        }:
            href = _attr(element, "href")
            if href:
                references.append(
                    TaxonomyDtsReference(f"linkbase_{local}", href, source_url)
                )
    return tuple(references)


def extract_taxonomy_role_definitions(
    source: str | bytes, *, source_url: str
) -> tuple[
    tuple[TaxonomyRoleDefinition, ...],
    tuple[TaxonomyArcroleDefinition, ...],
]:
    """Extract custom roleType and arcroleType declarations from an XSD."""
    root, _, _ = _safe_xml_root(source)
    roles: list[TaxonomyRoleDefinition] = []
    arcroles: list[TaxonomyArcroleDefinition] = []
    for element in root.iter():
        namespace, local = _split_tag(element.tag)
        if namespace != LINK_NS or local not in {"roleType", "arcroleType"}:
            continue
        definition_element = next(
            (
                child
                for child in list(element)
                if _split_tag(child.tag) == (LINK_NS, "definition")
            ),
            None,
        )
        definition = (
            "".join(definition_element.itertext()).strip()
            if definition_element is not None
            else None
        )
        used_on = tuple(
            "".join(child.itertext()).strip()
            for child in list(element)
            if _split_tag(child.tag) == (LINK_NS, "usedOn")
            and "".join(child.itertext()).strip()
        )
        element_id = element.attrib.get("id")
        if local == "roleType":
            role_uri = element.attrib.get("roleURI")
            if role_uri:
                roles.append(
                    TaxonomyRoleDefinition(
                        role_uri,
                        definition,
                        used_on,
                        element_id,
                        source_url,
                        tuple(sorted(element.attrib.items())),
                    )
                )
        else:
            arcrole_uri = element.attrib.get("arcroleURI")
            if arcrole_uri:
                arcroles.append(
                    TaxonomyArcroleDefinition(
                        arcrole_uri,
                        definition,
                        element.attrib.get("cyclesAllowed"),
                        used_on,
                        element_id,
                        source_url,
                        tuple(sorted(element.attrib.items())),
                    )
                )
    return tuple(roles), tuple(arcroles)


def parse_taxonomy_reference_linkbase(
    source: str | bytes,
    *,
    source_url: str,
    schemas: Mapping[str, Mapping[str, str]] | None = None,
) -> tuple[TaxonomyReference, ...]:
    """Extract reference resources and their parts from reference linkbases."""
    root, _, _ = _safe_xml_root(source)
    indexes = {
        _document_key(url): fragments
        for url, fragments in (schemas or {}).items()
    }
    references: list[TaxonomyReference] = []
    for extended_link in root.iter():
        namespace, link_name = _split_tag(extended_link.tag)
        if namespace != LINK_NS or not link_name.endswith("Link"):
            continue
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
            elif child_name == "reference":
                resources[label] = child
        for arc in list(extended_link):
            if _split_tag(arc.tag) != (LINK_NS, "referenceArc"):
                continue
            from_label = _attr(arc, "from")
            to_label = _attr(arc, "to")
            if not from_label or not to_label:
                continue
            href = locators.get(from_label)
            resource = resources.get(to_label)
            if not href or resource is None:
                continue
            part_attributes = tuple(
                (child.tag, tuple(sorted(child.attrib.items())))
                for child in list(resource)
                if child.attrib
            )
            parts = tuple(
                (
                    child.tag,
                    "".join(child.itertext()).strip(),
                )
                for child in list(resource)
                if "".join(child.itertext()).strip()
            )
            references.append(
                TaxonomyReference(
                    _fragment_qname(href, source_url, indexes),
                    href,
                    _attr(resource, "role"),
                    resource.attrib.get(f"{{{XML_NS}}}lang"),
                    parts,
                    source_url,
                    tuple(sorted(resource.attrib.items())),
                    _attr(extended_link, "role"),
                    _attr(arc, "arcrole"),
                    arc.attrib.get("order"),
                    part_attributes,
                    tuple(sorted(arc.attrib.items())),
                )
            )
    return tuple(references)


def parse_taxonomy_schema(
    source: str | bytes,
    *,
    source_url: str,
    schemas: Mapping[str, Mapping[str, str]] | None = None,
) -> TaxonomySchema:
    """Parse global concepts, imports/includes, linkbase refs and embedded arcs."""
    root, raw, namespaces = _safe_xml_root(source)
    target_namespace = root.attrib.get("targetNamespace")
    fragment_map: dict[str, str] = {}
    concepts: list[TaxonomyConcept] = []
    refs = extract_taxonomy_schema_references(raw, source_url=source_url)
    # Only global direct xs:element declarations are taxonomy concepts.
    for element in list(root):
        ns, local = _split_tag(element.tag)
        name = element.attrib.get("name")
        if ns != XSD_NS or local != "element" or not name:
            continue
        qname = f"{{{target_namespace}}}{name}" if target_namespace else name
        element_id = element.attrib.get("id")
        concepts.append(
            TaxonomyConcept(
                name,
                qname,
                element_id,
                _expanded_qname(
                    element.attrib.get("type"), namespaces, target_namespace
                ),
                _expanded_qname(
                    element.attrib.get("substitutionGroup"),
                    namespaces,
                    target_namespace,
                ),
                element.attrib.get(f"{{{XBRLI_NS}}}periodType"),
                element.attrib.get(f"{{{XBRLI_NS}}}balance"),
                element.attrib.get("abstract", "false").lower()
                in {"true", "1"},
                element.attrib.get("nillable", "false").lower()
                in {"true", "1"},
                source_url,
                element.attrib.get(f"{{{XBRLDT_NS}}}typedDomainRef"),
                tuple(sorted(element.attrib.items())),
            )
        )
        fragment_map[name] = qname
        if element_id:
            fragment_map[element_id] = qname
    linkbase_refs = tuple(
        dict.fromkeys(ref.href for ref in refs if ref.kind == "linkbase_ref")
    )
    indexes = {
        _document_key(url): fragments
        for url, fragments in (schemas or {}).items()
    }
    indexes[_document_key(source_url)] = fragment_map
    embedded_rels, embedded_labels = _relationship_and_label_data(
        root, source_url, indexes
    )
    warnings = ()
    if not concepts:
        warnings = (
            "Taxonomy schema contained no named global element declarations.",
        )
    role_definitions, arcrole_definitions = (
        extract_taxonomy_role_definitions(raw, source_url=source_url)
    )
    return TaxonomySchema(
        target_namespace,
        tuple(concepts),
        tuple(fragment_map.items()),
        linkbase_refs,
        refs,
        embedded_rels,
        embedded_labels,
        warnings,
        role_definitions,
        arcrole_definitions,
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
        _document_key(url): fragments
        for url, fragments in (schemas or {}).items()
    }
    return _relationship_and_label_data(root, source_url, indexes)


def _effective_relationships(
    relationships: tuple[TaxonomyRelationship, ...],
) -> tuple[TaxonomyRelationship, ...]:
    """Apply XBRL priority/prohibition rules to equivalent relationships."""
    groups: dict[tuple[object, ...], list[TaxonomyRelationship]] = defaultdict(list)
    for arc in relationships:
        key = (
            arc.network,
            arc.link_role,
            arc.arcrole,
            arc.arc_name,
            (
                urljoin(arc.source_url, arc.from_href)
                if arc.from_href
                else arc.from_qname
            ),
            (
                urljoin(arc.source_url, arc.to_href)
                if arc.to_href
                else arc.to_qname
            ),
            tuple(
                (name, value)
                for name, value in arc.attributes
                if _split_tag(name)[0] != XLINK_NS
                and _split_tag(name)[1] not in {"use", "priority"}
            ),
        )
        groups[key].append(arc)

    effective: list[TaxonomyRelationship] = []
    for arcs in groups.values():
        def get_priority(arc: TaxonomyRelationship) -> int:
            try:
                return int(arc.priority or "0")
            except ValueError:
                return 0

        highest_priority = max(get_priority(arc) for arc in arcs)
        top = [arc for arc in arcs if get_priority(arc) == highest_priority]
        if any(arc.use == "prohibited" for arc in top):
            continue
        effective.extend(top)
    return tuple(effective)


def _effective_definition_relationships(
    relationships: tuple[TaxonomyRelationship, ...],
) -> tuple[TaxonomyRelationship, ...]:
    """Return effective dimensional definition arcs after precedence rules."""
    return tuple(
        arc
        for arc in _effective_relationships(relationships)
        if (
            arc.network == "definition"
            and arc.arcrole in DIMENSION_ARCROLES
            and arc.from_qname
            and arc.to_qname
        )
    )


def build_taxonomy_relationship_networks(
    relationships: tuple[TaxonomyRelationship, ...],
) -> tuple[TaxonomyRelationshipNetwork, ...]:
    """Build role-qualified relationship graphs and detect directed cycles.

    The output retains effective arcs, roots and cycle paths. Completeness
    denotes resolved endpoints only; cycle legality depends on arcrole rules.
    This builder does not evaluate calculation values or infer presentation
    semantics.
    """
    effective = _effective_relationships(relationships)
    grouped: dict[
        tuple[str, str | None, str | None], list[TaxonomyRelationship]
    ] = {}
    for arc in effective:
        key = (arc.network, arc.link_role, arc.arcrole)
        grouped.setdefault(key, []).append(arc)

    networks: list[TaxonomyRelationshipNetwork] = []
    for (network, link_role, arcrole), arcs in grouped.items():
        adjacency: dict[str, list[str]] = defaultdict(list)
        nodes: list[str] = []
        incoming: set[str] = set()
        warnings: list[str] = []
        complete = True
        for arc in arcs:
            if not arc.from_qname or not arc.to_qname:
                complete = False
                warnings.append(
                    "A relationship has an unresolved locator endpoint."
                )
                continue
            if arc.from_qname not in nodes:
                nodes.append(arc.from_qname)
            if arc.to_qname not in nodes:
                nodes.append(arc.to_qname)
            adjacency[arc.from_qname].append(arc.to_qname)
            incoming.add(arc.to_qname)

        roots = tuple(node for node in nodes if node not in incoming)
        states: dict[str, int] = {}
        cycles: list[tuple[str, ...]] = []
        cycle_keys: set[frozenset[str]] = set()
        for start in nodes:
            if states.get(start, 0) != 0:
                continue
            stack: list[tuple[str, int]] = [(start, 0)]
            active: list[str] = [start]
            active_index: dict[str, int] = {start: 0}
            states[start] = 1
            while stack:
                node, edge_index = stack[-1]
                children = adjacency.get(node, ())
                if edge_index < len(children):
                    child = children[edge_index]
                    stack[-1] = (node, edge_index + 1)
                    child_state = states.get(child, 0)
                    if child_state == 0:
                        states[child] = 1
                        active_index[child] = len(active)
                        active.append(child)
                        stack.append((child, 0))
                    elif child_state == 1:
                        cycle_start = active_index[child]
                        cycle = (*active[cycle_start:], child)
                        key = frozenset(cycle[:-1])
                        if key not in cycle_keys:
                            cycle_keys.add(key)
                            cycles.append(cycle)
                else:
                    stack.pop()
                    states[node] = 2
                    active.pop()
                    active_index.pop(node, None)
        if cycles:
            warnings.append(
                f"{len(cycles)} directed relationship cycle(s) detected."
            )
        if not roots and nodes:
            warnings.append(
                "The network has no root concepts; it may be cyclic."
            )
        networks.append(
            TaxonomyRelationshipNetwork(
                network=network,
                link_role=link_role,
                arcrole=arcrole,
                relationships=tuple(arcs),
                roots=roots,
                cycles=tuple(cycles),
                complete=complete,
                warnings=tuple(dict.fromkeys(warnings)),
            )
        )
    return tuple(networks)


def build_dimensional_relationship_sets(
    relationships: tuple[TaxonomyRelationship, ...],
    concepts: tuple[TaxonomyConcept, ...],
) -> tuple[TaxonomyDimensionalRelationshipSet, ...]:
    """Traverse targetRole-aware all/notAll dimensional relationship sets."""
    effective = _effective_definition_relationships(relationships)
    index: dict[tuple[str, str | None, str], list[TaxonomyRelationship]] = (
        defaultdict(list)
    )
    for arc in effective:
        if arc.arcrole and arc.from_qname:
            index[(arc.arcrole, arc.link_role, arc.from_qname)].append(arc)
    concept_index = {concept.qname: concept for concept in concepts}

    def arcs(arcrole: str, role: str | None, source: str):
        return tuple(index.get((arcrole, role, source), ()))

    def role_after(arc: TaxonomyRelationship):
        return arc.target_role or arc.link_role

    def member_tree(domain: str, role: str | None):
        output: list[TaxonomyDimensionMember] = []
        warnings: list[str] = []
        active: set[tuple[str | None, str]] = set()
        visited: set[tuple[str | None, str]] = set()
        complete = True

        def walk(node: str, current_role: str | None):
            nonlocal complete
            key = (current_role, node)
            if key in active:
                complete = False
                warnings.append(f"Domain-member cycle detected at {node}.")
                return
            if key in visited:
                return
            active.add(key)
            visited.add(key)
            for edge in arcs(
                "http://xbrl.org/int/dim/arcrole/domain-member",
                current_role,
                node,
            ):
                if not edge.to_qname:
                    complete = False
                    warnings.append("Unresolved domain-member endpoint.")
                    continue
                output.append(
                    TaxonomyDimensionMember(
                        edge.to_qname,
                        edge.usable not in {"false", "0"},
                        edge.order,
                        edge.link_role,
                    )
                )
                walk(edge.to_qname, role_after(edge))
            active.remove(key)

        walk(domain, role)
        return tuple(output), complete, tuple(dict.fromkeys(warnings))

    result: list[TaxonomyDimensionalRelationshipSet] = []
    root_arcroles = {
        "http://xbrl.org/int/dim/arcrole/all",
        "http://xbrl.org/int/dim/arcrole/notAll",
    }
    for primary in effective:
        if (
            primary.arcrole not in root_arcroles
            or not primary.from_qname
            or not primary.to_qname
        ):
            continue
        role = role_after(primary)
        cube_edges = arcs(
            "http://xbrl.org/int/dim/arcrole/hypercube-dimension",
            role,
            primary.to_qname,
        )
        warnings: list[str] = []
        complete = bool(cube_edges)
        if not cube_edges:
            warnings.append("No hypercube-dimension relationships found.")
        dims: list[TaxonomyDimension] = []
        for cube_edge in cube_edges:
            dim_qname = cube_edge.to_qname
            if not dim_qname:
                complete = False
                warnings.append("Unresolved dimension endpoint.")
                continue
            dim_role = role_after(cube_edge)
            domain_edges = arcs(
                "http://xbrl.org/int/dim/arcrole/dimension-domain",
                dim_role,
                dim_qname,
            )
            domain = domain_edges[0].to_qname if domain_edges else None
            domain_role = (
                role_after(domain_edges[0]) if domain_edges else dim_role
            )
            concept = concept_index.get(dim_qname)
            dim_type = (
                "typed" if concept and concept.typed_domain_ref else "explicit"
            )
            dim_warnings: list[str] = []
            members: tuple[TaxonomyDimensionMember, ...] = ()
            dim_complete = True
            typed_domain_ref = (
                concept.typed_domain_ref if concept is not None else None
            )
            if dim_type == "explicit":
                if domain is None:
                    dim_complete = False
                    dim_warnings.append(
                        "No dimension-domain relationship found."
                    )
                else:
                    domain_edge = domain_edges[0]
                    members, members_complete, member_warnings = member_tree(
                        domain, domain_role
                    )
                    # xbrldt:usable on dimension-domain governs the domain
                    # concept itself, not only its descendants.
                    members = (
                        TaxonomyDimensionMember(
                            domain,
                            domain_edge.usable not in {"false", "0"},
                            domain_edge.order,
                            domain_edge.link_role,
                        ),
                        *members,
                    )
                    dim_complete = dim_complete and members_complete
                    dim_warnings.extend(member_warnings)
            defaults = (
                arcs(
                    "http://xbrl.org/int/dim/arcrole/dimension-default",
                    domain_edges[0].link_role,
                    dim_qname,
                )
                if domain_edges
                else ()
            )
            default_member = defaults[0].to_qname if defaults else None
            if default_member is not None:
                default_record = next(
                    (
                        member
                        for member in members
                        if member.qname == default_member
                    ),
                    None,
                )
                if default_record is None:
                    dim_warnings.append(
                        "Default member is not in the dimension domain tree."
                    )
                elif not default_record.usable:
                    dim_warnings.append(
                        "Default member is marked unusable; dimensional metadata "
                        "is incomplete for validation use."
                    )
                    dim_complete = False
            if dim_type == "typed" and not typed_domain_ref:
                dim_complete = False
                dim_warnings.append("Typed dimension has no typedDomainRef.")
            if not dim_complete:
                complete = False
            dims.append(
                TaxonomyDimension(
                    dim_qname,
                    dim_type,
                    domain,
                    default_member,
                    members,
                    dim_complete,
                    tuple(dict.fromkeys(dim_warnings)),
                    typed_domain_ref,
                )
            )
        closed = (
            True
            if primary.closed in {"true", "1"}
            else False
            if primary.closed in {"false", "0"}
            else None
        )
        context_element = primary.context_element
        if closed is None:
            complete = False
            warnings.append(
                "Hypercube relationship has no valid closed attribute."
            )
        if context_element not in {"segment", "scenario"}:
            complete = False
            warnings.append(
                "Hypercube relationship has no valid contextElement attribute."
            )
        result.append(
            TaxonomyDimensionalRelationshipSet(
                primary.from_qname,
                primary.to_qname,
                primary.link_role,
                primary.arcrole,
                closed,
                context_element,
                tuple(dims),
                complete,
                tuple(warnings),
            )
        )
    return tuple(result)


__all__ = [
    "TaxonomyArcroleDefinition",
    "TaxonomyConcept",
    "TaxonomyData",
    "TaxonomyDtsReference",
    "TaxonomyLabel",
    "TaxonomyReference",
    "TaxonomyRelationship",
    "TaxonomyRelationshipNetwork",
    "TaxonomyRoleDefinition",
    "TaxonomySchema",
    "TaxonomyDimension",
    "TaxonomyDimensionMember",
    "TaxonomyDimensionalRelationshipSet",
    "build_dimensional_relationship_sets",
    "build_taxonomy_relationship_networks",
    "extract_schema_refs",
    "extract_linkbase_refs",
    "extract_taxonomy_linkbase_references",
    "extract_taxonomy_schema_references",
    "parse_taxonomy_linkbase",
    "parse_taxonomy_reference_linkbase",
    "extract_taxonomy_role_definitions",
    "parse_taxonomy_schema",
    "validate_sec_taxonomy_url",
    "validate_taxonomy_url",
]
