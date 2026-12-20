"""Source-faithful extraction of native XBRL 2.1 instance XML."""

from __future__ import annotations

import io
import re
import stat
import zipfile
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
from fractions import Fraction
from pathlib import PurePosixPath
from xml.etree import ElementTree as ET

XBRLI_NS = "http://www.xbrl.org/2003/instance"
XLINK_NS = "http://www.w3.org/1999/xlink"
LINK_NS = "http://www.xbrl.org/2003/linkbase"
XBRLDI_NS = "http://xbrl.org/2006/xbrldi"
XML_NS = "http://www.w3.org/XML/1998/namespace"
XSI_NS = "http://www.w3.org/2001/XMLSchema-instance"
_MAX_NUMERIC_LEXICAL_LENGTH = 1_000
_MAX_DECIMAL_ADJUSTED_EXPONENT = 1_000

_DOCTYPE_OR_ENTITY = re.compile(rb"<!\s*(?:DOCTYPE|ENTITY)\b", re.IGNORECASE)
_XML_SUFFIXES = {".xml", ".xbrl"}


@dataclass(frozen=True, slots=True)
class XbrlInstanceDimension:
    """An explicit or typed dimension in a context segment or scenario."""

    axis: str
    axis_expanded: str | None
    member: str
    member_expanded: str | None
    kind: str
    location: str
    member_xml: str | None
    attributes: tuple[tuple[str, str], ...]


@dataclass(frozen=True, slots=True)
class XbrlInstanceContextContent:
    """A non-dimensional element preserved from a segment or scenario."""

    location: str
    qname: str
    text: str
    serialized_xml: str
    attributes: tuple[tuple[str, str], ...]


@dataclass(frozen=True, slots=True)
class XbrlInstanceContext:
    """Entity, period, dimensional and additional context information."""

    id: str
    entity_scheme: str | None
    entity_identifier: str | None
    period_start: str | None
    period_end: str | None
    period_instant: str | None
    period_forever: bool
    dimensions: tuple[XbrlInstanceDimension, ...]
    additional_content: tuple[XbrlInstanceContextContent, ...]
    segment_xml: str | None
    scenario_xml: str | None
    attributes: tuple[tuple[str, str], ...]
    serialized_xml: str


@dataclass(frozen=True, slots=True)
class XbrlInstanceUnit:
    """A simple or compound XBRL unit, retaining lexical measures."""

    id: str
    measures: tuple[str, ...]
    measures_expanded: tuple[str | None, ...]
    numerator: tuple[str, ...]
    numerator_expanded: tuple[str | None, ...]
    denominator: tuple[str, ...]
    denominator_expanded: tuple[str | None, ...]
    attributes: tuple[tuple[str, str], ...]
    serialized_xml: str


@dataclass(frozen=True, slots=True)
class XbrlInstanceFact:
    """An XBRL item fact with unmodified lexical value and all attributes."""

    fact_key: str
    id: str | None
    concept_qname: str
    context_ref: str | None
    unit_ref: str | None
    raw_value: str
    decimal_value: Decimal | None
    decimals: str | None
    precision: str | None
    is_nil: bool
    language: str | None
    fraction_numerator: str | None
    fraction_denominator: str | None
    parent_tuple_key: str | None
    attributes: tuple[tuple[str, str], ...]
    serialized_xml: str


@dataclass(frozen=True, slots=True)
class XbrlInstanceTuple:
    """A tuple fact and its ordered child item/tuple relationships."""

    tuple_key: str
    id: str | None
    concept_qname: str
    parent_tuple_key: str | None
    child_fact_keys: tuple[str, ...]
    child_tuple_keys: tuple[str, ...]
    child_order: tuple[tuple[str, str], ...]
    attributes: tuple[tuple[str, str], ...]
    serialized_xml: str


@dataclass(frozen=True, slots=True)
class XbrlInstanceDtsReference:
    """A schema, linkbase, role or arcrole reference on the instance root."""

    kind: str
    href: str | None
    role_uri: str | None
    arcrole_uri: str | None
    attributes: tuple[tuple[str, str], ...]


@dataclass(frozen=True, slots=True)
class XbrlInstanceFootnote:
    """A footnote resource in a native XBRL 2.1 instance."""

    resource_id: str
    id: str | None
    label: str
    value: str
    role: str | None
    language: str | None
    link_role: str | None
    attributes: tuple[tuple[str, str], ...]
    serialized_xml: str


@dataclass(frozen=True, slots=True)
class XbrlInstanceFootnoteLocator:
    """One fact or tuple locator in a native XBRL footnoteLink."""

    locator_id: str
    label: str
    href: str | None
    target_id: str | None
    target_kind: str | None
    link_role: str | None
    attributes: tuple[tuple[str, str], ...]


@dataclass(frozen=True, slots=True)
class XbrlInstanceFootnoteRelationship:
    """A native XBRL fact/tuple-to-footnote relationship."""

    from_refs: tuple[str, ...]
    to_refs: tuple[str, ...]
    arcrole: str | None
    link_role: str | None
    order: str | None
    from_fact_ids: tuple[str, ...]
    from_tuple_ids: tuple[str, ...]
    to_footnote_resource_ids: tuple[str, ...]
    unresolved_from_refs: tuple[str, ...]
    unresolved_to_refs: tuple[str, ...]
    attributes: tuple[tuple[str, str], ...]


@dataclass(frozen=True, slots=True)
class XbrlInstanceData:
    """Facts, contexts, units, DTS references and footnote networks."""

    namespace: str
    namespace_bindings: tuple[tuple[str, str], ...]
    root_attributes: tuple[tuple[str, str], ...]
    contexts: tuple[XbrlInstanceContext, ...]
    units: tuple[XbrlInstanceUnit, ...]
    facts: tuple[XbrlInstanceFact, ...]
    tuples: tuple[XbrlInstanceTuple, ...]
    dts_references: tuple[XbrlInstanceDtsReference, ...]
    footnotes: tuple[XbrlInstanceFootnote, ...]
    footnote_locators: tuple[XbrlInstanceFootnoteLocator, ...]
    footnote_relationships: tuple[XbrlInstanceFootnoteRelationship, ...]
    warnings: tuple[str, ...]


def _split_tag(tag: str) -> tuple[str, str]:
    if tag.startswith("{") and "}" in tag:
        namespace, local = tag[1:].split("}", 1)
        return namespace, local
    return "", tag


def _text(element: ET.Element | None) -> str:
    return "".join(element.itertext()).strip() if element is not None else ""


def _serialized(element: ET.Element) -> str:
    return ET.tostring(element, encoding="unicode")


def _namespace_map(raw: bytes) -> dict[str, str]:
    namespaces: dict[str, str] = {}
    for _, pair in ET.iterparse(io.BytesIO(raw), events=("start-ns",)):
        prefix, uri = pair
        namespaces[prefix or ""] = uri
    return namespaces


def _parse_xml_with_namespace_scopes(
    raw: bytes,
) -> tuple[ET.Element, dict[str, str], dict[int, dict[str, str]]]:
    """Parse XML while retaining the namespace bindings active per element."""
    iterator = ET.iterparse(
        io.BytesIO(raw),
        events=("start", "end", "start-ns", "end-ns"),
    )
    namespaces: dict[str, str] = {}
    all_namespaces: dict[str, str] = {}
    pending: list[tuple[str, str]] = []
    previous_scopes: list[dict[str, str]] = []
    element_scopes: dict[int, dict[str, str]] = {}
    root: ET.Element | None = None
    for event, item in iterator:
        if event == "start-ns":
            prefix, uri = item
            normalized_prefix = prefix or ""
            pending.append((normalized_prefix, uri))
            all_namespaces.setdefault(normalized_prefix, uri)
        elif event == "start":
            if root is None:
                root = item
            previous_scopes.append(dict(namespaces))
            namespaces.update(pending)
            pending.clear()
            element_scopes[id(item)] = dict(namespaces)
        elif event == "end":
            namespaces = previous_scopes.pop()
    if root is None:
        raise ET.ParseError("The XBRL instance XML has no document element.")
    return root, all_namespaces, element_scopes


def _resolve_qname(value: str | None, namespaces: dict[str, str]) -> str | None:
    if value is None:
        return None
    lexical = value.strip()
    if not lexical:
        return None
    if lexical.startswith("{") and "}" in lexical:
        return lexical
    if ":" in lexical:
        prefix, local = lexical.split(":", 1)
        namespace = namespaces.get(prefix)
        return f"{{{namespace}}}{local}" if namespace else None
    namespace = namespaces.get("")
    return f"{{{namespace}}}{lexical}" if namespace else None


def _decimal(value: str) -> Decimal | None:
    lexical = value.strip()
    if not lexical or len(lexical) > _MAX_NUMERIC_LEXICAL_LENGTH:
        return None
    try:
        parsed = Decimal(lexical)
    except InvalidOperation:
        return None
    if (
        not parsed.is_finite()
        or abs(parsed.adjusted()) > _MAX_DECIMAL_ADJUSTED_EXPONENT
    ):
        return None
    return parsed


def _fraction_decimal(
    numerator: Decimal, denominator: Decimal
) -> Decimal | None:
    if denominator == 0:
        return None
    for value in (numerator, denominator):
        exponent = value.as_tuple().exponent
        if (
            not value.is_finite()
            or len(value.as_tuple().digits) > _MAX_NUMERIC_LEXICAL_LENGTH
            or not isinstance(exponent, int)
            or abs(exponent) > _MAX_DECIMAL_ADJUSTED_EXPONENT
        ):
            return None
    ratio = Fraction(numerator) / Fraction(denominator)
    remaining = ratio.denominator
    twos = 0
    fives = 0
    while remaining % 2 == 0:
        remaining //= 2
        twos += 1
    while remaining % 5 == 0:
        remaining //= 5
        fives += 1
    if remaining != 1:
        return None
    scale = max(twos, fives)
    if scale > 28:
        return None
    scaled = ratio.numerator
    scaled *= 2 ** (scale - twos)
    scaled *= 5 ** (scale - fives)
    return Decimal(f"{scaled}e-{scale}")


def _direct_child(
    parent: ET.Element | None, namespace: str, local_name: str
) -> ET.Element | None:
    if parent is None:
        return None
    target = f"{{{namespace}}}{local_name}"
    return next((child for child in list(parent) if child.tag == target), None)


def _direct_children(
    parent: ET.Element | None, namespace: str, local_name: str
) -> tuple[ET.Element, ...]:
    if parent is None:
        return ()
    target = f"{{{namespace}}}{local_name}"
    return tuple(child for child in list(parent) if child.tag == target)


def _parse_contexts(
    root: ET.Element,
    namespaces: dict[str, str],
    namespace_scopes: dict[int, dict[str, str]],
) -> tuple[XbrlInstanceContext, ...]:
    contexts: list[XbrlInstanceContext] = []
    for context in root.iter(f"{{{XBRLI_NS}}}context"):
        context_id = context.attrib.get("id")
        if not context_id:
            continue
        entity = _direct_child(context, XBRLI_NS, "entity")
        identifier = _direct_child(entity, XBRLI_NS, "identifier")
        period = _direct_child(context, XBRLI_NS, "period")
        start = _direct_child(period, XBRLI_NS, "startDate")
        end = _direct_child(period, XBRLI_NS, "endDate")
        instant = _direct_child(period, XBRLI_NS, "instant")
        forever = _direct_child(period, XBRLI_NS, "forever") is not None

        segment = _direct_child(entity, XBRLI_NS, "segment")
        scenario = _direct_child(context, XBRLI_NS, "scenario")
        dimensions: list[XbrlInstanceDimension] = []
        additional: list[XbrlInstanceContextContent] = []
        for location, container in (
            ("segment", segment),
            ("scenario", scenario),
        ):
            if container is None:
                continue
            for child in list(container):
                namespace, local = _split_tag(child.tag)
                if namespace == XBRLDI_NS and local in {
                    "explicitMember",
                    "typedMember",
                }:
                    axis = child.attrib.get("dimension", "")
                    member = _text(child)
                    typed_child = (
                        next(iter(list(child)), None)
                        if local == "typedMember"
                        else None
                    )
                    dimensions.append(
                        XbrlInstanceDimension(
                            axis=axis,
                            axis_expanded=_resolve_qname(
                                axis,
                                namespace_scopes.get(id(child), namespaces),
                            ),
                            member=member,
                            member_expanded=(
                                _resolve_qname(
                                    member,
                                    namespace_scopes.get(id(child), namespaces),
                                )
                                if local == "explicitMember"
                                else None
                            ),
                            kind=(
                                "explicit"
                                if local == "explicitMember"
                                else "typed"
                            ),
                            location=location,
                            member_xml=(
                                _serialized(typed_child)
                                if typed_child is not None
                                else None
                            ),
                            attributes=tuple(sorted(child.attrib.items())),
                        )
                    )
                else:
                    additional.append(
                        XbrlInstanceContextContent(
                            location=location,
                            qname=child.tag,
                            text=_text(child),
                            serialized_xml=_serialized(child),
                            attributes=tuple(sorted(child.attrib.items())),
                        )
                    )
        contexts.append(
            XbrlInstanceContext(
                id=context_id,
                entity_scheme=(
                    identifier.attrib.get("scheme")
                    if identifier is not None
                    else None
                ),
                entity_identifier=_text(identifier),
                period_start=_text(start) or None,
                period_end=_text(end) or None,
                period_instant=_text(instant) or None,
                period_forever=forever,
                dimensions=tuple(dimensions),
                additional_content=tuple(additional),
                segment_xml=_serialized(segment)
                if segment is not None
                else None,
                scenario_xml=(
                    _serialized(scenario) if scenario is not None else None
                ),
                attributes=tuple(sorted(context.attrib.items())),
                serialized_xml=_serialized(context),
            )
        )
    return tuple(contexts)


def _parse_units(
    root: ET.Element,
    namespaces: dict[str, str],
    namespace_scopes: dict[int, dict[str, str]],
) -> tuple[XbrlInstanceUnit, ...]:
    units: list[XbrlInstanceUnit] = []
    for unit in root.iter(f"{{{XBRLI_NS}}}unit"):
        unit_id = unit.attrib.get("id")
        if not unit_id:
            continue
        divide = _direct_child(unit, XBRLI_NS, "divide")
        if divide is None:
            measures = tuple(
                _text(item)
                for item in _direct_children(unit, XBRLI_NS, "measure")
            )
            units.append(
                XbrlInstanceUnit(
                    id=unit_id,
                    measures=measures,
                    measures_expanded=tuple(
                        _resolve_qname(
                            _text(item),
                            namespace_scopes.get(id(item), namespaces),
                        )
                        for item in _direct_children(unit, XBRLI_NS, "measure")
                    ),
                    numerator=(),
                    numerator_expanded=(),
                    denominator=(),
                    denominator_expanded=(),
                    attributes=tuple(sorted(unit.attrib.items())),
                    serialized_xml=_serialized(unit),
                )
            )
            continue
        numerator_container = _direct_child(divide, XBRLI_NS, "unitNumerator")
        denominator_container = _direct_child(
            divide, XBRLI_NS, "unitDenominator"
        )
        numerator = tuple(
            _text(item)
            for item in _direct_children(
                numerator_container, XBRLI_NS, "measure"
            )
        )
        denominator = tuple(
            _text(item)
            for item in _direct_children(
                denominator_container, XBRLI_NS, "measure"
            )
        )
        units.append(
            XbrlInstanceUnit(
                id=unit_id,
                measures=(),
                measures_expanded=(),
                numerator=numerator,
                numerator_expanded=tuple(
                    _resolve_qname(
                        _text(item), namespace_scopes.get(id(item), namespaces)
                    )
                    for item in _direct_children(
                        numerator_container, XBRLI_NS, "measure"
                    )
                ),
                denominator=denominator,
                denominator_expanded=tuple(
                    _resolve_qname(
                        _text(item), namespace_scopes.get(id(item), namespaces)
                    )
                    for item in _direct_children(
                        denominator_container, XBRLI_NS, "measure"
                    )
                ),
                attributes=tuple(sorted(unit.attrib.items())),
                serialized_xml=_serialized(unit),
            )
        )
    return tuple(units)


def _inherited_language(
    element: ET.Element,
    parents: dict[ET.Element, ET.Element],
    inherited: str | None,
) -> str | None:
    current: ET.Element | None = element
    while current is not None:
        language = current.attrib.get(f"{{{XML_NS}}}lang")
        if language is not None:
            return language
        current = parents.get(current)
    return inherited


def _parse_facts_and_tuples(
    root: ET.Element,
    parents: dict[ET.Element, ET.Element],
) -> tuple[tuple[XbrlInstanceFact, ...], tuple[XbrlInstanceTuple, ...]]:
    facts: list[XbrlInstanceFact] = []
    tuple_records: list[dict[str, object]] = []
    fact_counter = 0
    tuple_counter = 0

    def visit(
        container: ET.Element,
        parent_tuple_key: str | None,
        inherited_language: str | None,
    ) -> tuple[list[str], list[str], list[tuple[str, str]]]:
        nonlocal fact_counter, tuple_counter
        child_fact_keys: list[str] = []
        child_tuple_keys: list[str] = []
        child_order: list[tuple[str, str]] = []
        for child in list(container):
            namespace, local = _split_tag(child.tag)
            if namespace in {XBRLI_NS, LINK_NS}:
                continue
            language = _inherited_language(child, parents, inherited_language)
            context_ref = child.attrib.get("contextRef")
            if context_ref is not None:
                fact_counter += 1
                fact_key = f"fact:{fact_counter}"
                numerator_node = next(
                    (
                        item
                        for item in list(child)
                        if _split_tag(item.tag)[1] == "numerator"
                    ),
                    None,
                )
                denominator_node = next(
                    (
                        item
                        for item in list(child)
                        if _split_tag(item.tag)[1] == "denominator"
                    ),
                    None,
                )
                numerator = _text(numerator_node) or None
                denominator = _text(denominator_node) or None
                raw_value = (
                    f"{numerator}/{denominator}"
                    if numerator is not None and denominator is not None
                    else _text(child)
                )
                nil = child.attrib.get(f"{{{XSI_NS}}}nil", "").lower() in {
                    "true",
                    "1",
                }
                numeric_value: Decimal | None = None
                if (
                    not nil
                    and numerator is not None
                    and denominator is not None
                ):
                    parsed_numerator = _decimal(numerator)
                    parsed_denominator = _decimal(denominator)
                    if (
                        parsed_numerator is not None
                        and parsed_denominator is not None
                    ):
                        numeric_value = _fraction_decimal(
                            parsed_numerator, parsed_denominator
                        )
                elif not nil and child.attrib.get("unitRef"):
                    numeric_value = _decimal(raw_value)
                fact = XbrlInstanceFact(
                    fact_key=fact_key,
                    id=child.attrib.get("id"),
                    concept_qname=child.tag,
                    context_ref=context_ref,
                    unit_ref=child.attrib.get("unitRef"),
                    raw_value=raw_value,
                    decimal_value=numeric_value,
                    decimals=child.attrib.get("decimals"),
                    precision=child.attrib.get("precision"),
                    is_nil=nil,
                    language=language,
                    fraction_numerator=numerator,
                    fraction_denominator=denominator,
                    parent_tuple_key=parent_tuple_key,
                    attributes=tuple(sorted(child.attrib.items())),
                    serialized_xml=_serialized(child),
                )
                facts.append(fact)
                child_fact_keys.append(fact_key)
                child_order.append(("item", fact_key))
                continue

            if local in {
                "schemaRef",
                "linkbaseRef",
                "roleRef",
                "arcroleRef",
                "footnoteLink",
            }:
                continue
            tuple_counter += 1
            tuple_key = f"tuple:{tuple_counter}"
            record: dict[str, object] = {
                "tuple_key": tuple_key,
                "id": child.attrib.get("id"),
                "concept_qname": child.tag,
                "parent_tuple_key": parent_tuple_key,
                "attributes": tuple(sorted(child.attrib.items())),
                "serialized_xml": _serialized(child),
                "child_fact_keys": (),
                "child_tuple_keys": (),
                "child_order": (),
            }
            tuple_records.append(record)
            nested_facts, nested_tuples, nested_order = visit(
                child, tuple_key, language
            )
            record["child_fact_keys"] = tuple(nested_facts)
            record["child_tuple_keys"] = tuple(nested_tuples)
            record["child_order"] = tuple(nested_order)
            child_tuple_keys.append(tuple_key)
            child_order.append(("tuple", tuple_key))
        return child_fact_keys, child_tuple_keys, child_order

    visit(root, None, root.attrib.get(f"{{{XML_NS}}}lang"))
    tuples = tuple(
        XbrlInstanceTuple(
            tuple_key=str(record["tuple_key"]),
            id=record["id"] if isinstance(record["id"], str) else None,
            concept_qname=str(record["concept_qname"]),
            parent_tuple_key=(
                record["parent_tuple_key"]
                if isinstance(record["parent_tuple_key"], str)
                else None
            ),
            child_fact_keys=tuple(record["child_fact_keys"]),  # type: ignore[arg-type]
            child_tuple_keys=tuple(record["child_tuple_keys"]),  # type: ignore[arg-type]
            child_order=tuple(record["child_order"]),  # type: ignore[arg-type]
            attributes=tuple(record["attributes"]),  # type: ignore[arg-type]
            serialized_xml=str(record["serialized_xml"]),
        )
        for record in tuple_records
    )
    return tuple(facts), tuples


def _parse_dts_references(
    root: ET.Element,
) -> tuple[XbrlInstanceDtsReference, ...]:
    references: list[XbrlInstanceDtsReference] = []
    for child in list(root):
        namespace, local = _split_tag(child.tag)
        if namespace != LINK_NS or local not in {
            "schemaRef",
            "linkbaseRef",
            "roleRef",
            "arcroleRef",
        }:
            continue
        references.append(
            XbrlInstanceDtsReference(
                kind=local.removesuffix("Ref").lower(),
                href=child.attrib.get(f"{{{XLINK_NS}}}href"),
                role_uri=child.attrib.get("roleURI"),
                arcrole_uri=child.attrib.get("arcroleURI"),
                attributes=tuple(sorted(child.attrib.items())),
            )
        )
    return tuple(references)


def _parse_footnote_links(
    root: ET.Element,
    facts: tuple[XbrlInstanceFact, ...],
    tuples: tuple[XbrlInstanceTuple, ...],
) -> tuple[
    tuple[XbrlInstanceFootnote, ...],
    tuple[XbrlInstanceFootnoteLocator, ...],
    tuple[XbrlInstanceFootnoteRelationship, ...],
    tuple[str, ...],
]:
    target_ids = {fact.id: "item_fact" for fact in facts if fact.id is not None}
    target_ids.update(
        {item.id: "tuple" for item in tuples if item.id is not None}
    )
    footnotes: list[XbrlInstanceFootnote] = []
    locators: list[XbrlInstanceFootnoteLocator] = []
    relationships: list[XbrlInstanceFootnoteRelationship] = []
    warnings: list[str] = []
    resource_counter = 0
    locator_counter = 0

    for link in root.iter(f"{{{LINK_NS}}}footnoteLink"):
        xlink_type = link.attrib.get(f"{{{XLINK_NS}}}type")
        if xlink_type not in {None, "extended"}:
            continue
        link_role = link.attrib.get(f"{{{XLINK_NS}}}role")
        locator_map: dict[str, list[tuple[str, str]]] = {}
        locator_labels: set[str] = set()
        resources: dict[str, list[str]] = {}

        for child in list(link):
            namespace, local = _split_tag(child.tag)
            label = child.attrib.get(f"{{{XLINK_NS}}}label")
            xlink_type = child.attrib.get(f"{{{XLINK_NS}}}type")
            if (
                namespace == LINK_NS
                and local == "loc"
                and xlink_type
                in {
                    None,
                    "locator",
                }
            ):
                if not label:
                    warnings.append("A footnote locator has no XLink label.")
                    continue
                locator_labels.add(label)
                href = child.attrib.get(f"{{{XLINK_NS}}}href")
                fragment = href[1:] if href and href.startswith("#") else None
                target_id = fragment if fragment in target_ids else None
                target_kind = target_ids.get(target_id) if target_id else None
                locator_counter += 1
                locators.append(
                    XbrlInstanceFootnoteLocator(
                        locator_id=f"instance-footnote-locator-{locator_counter}",
                        label=label,
                        href=href,
                        target_id=target_id,
                        target_kind=target_kind,
                        link_role=link_role,
                        attributes=tuple(sorted(child.attrib.items())),
                    )
                )
                if target_id and target_kind:
                    locator_map.setdefault(label, []).append(
                        (target_id, target_kind)
                    )
            elif (
                namespace == LINK_NS
                and local == "footnote"
                and xlink_type
                in {
                    None,
                    "resource",
                }
            ):
                if not label:
                    warnings.append("A footnote resource has no XLink label.")
                    continue
                resource_counter += 1
                resource_id = f"instance-footnote-{resource_counter}"
                footnote = XbrlInstanceFootnote(
                    resource_id=resource_id,
                    id=child.attrib.get("id"),
                    label=label,
                    value=_text(child),
                    role=child.attrib.get(f"{{{XLINK_NS}}}role"),
                    language=child.attrib.get(f"{{{XML_NS}}}lang")
                    or link.attrib.get(f"{{{XML_NS}}}lang"),
                    link_role=link_role,
                    attributes=tuple(sorted(child.attrib.items())),
                    serialized_xml=_serialized(child),
                )
                footnotes.append(footnote)
                resources.setdefault(label, []).append(resource_id)

        for arc in list(link):
            if arc.tag != f"{{{LINK_NS}}}footnoteArc":
                continue
            if arc.attrib.get(f"{{{XLINK_NS}}}type") not in {None, "arc"}:
                continue
            from_refs = tuple(arc.attrib.get(f"{{{XLINK_NS}}}from", "").split())
            to_refs = tuple(arc.attrib.get(f"{{{XLINK_NS}}}to", "").split())
            from_fact_ids = tuple(
                target_id
                for reference in from_refs
                for target_id, kind in locator_map.get(reference, ())
                if kind == "item_fact"
            )
            from_tuple_ids = tuple(
                target_id
                for reference in from_refs
                for target_id, kind in locator_map.get(reference, ())
                if kind == "tuple"
            )
            to_resource_ids = tuple(
                resource_id
                for reference in to_refs
                for resource_id in resources.get(reference, ())
            )
            unresolved_from = tuple(
                reference
                for reference in from_refs
                if reference not in locator_labels
                or not locator_map.get(reference)
            )
            unresolved_to = tuple(
                reference for reference in to_refs if reference not in resources
            )
            if unresolved_from or unresolved_to:
                warnings.append(
                    "A footnoteArc contains unresolved endpoint labels."
                )
            relationships.append(
                XbrlInstanceFootnoteRelationship(
                    from_refs=from_refs,
                    to_refs=to_refs,
                    arcrole=arc.attrib.get(f"{{{XLINK_NS}}}arcrole"),
                    link_role=link_role,
                    order=arc.attrib.get("order"),
                    from_fact_ids=tuple(dict.fromkeys(from_fact_ids)),
                    from_tuple_ids=tuple(dict.fromkeys(from_tuple_ids)),
                    to_footnote_resource_ids=tuple(
                        dict.fromkeys(to_resource_ids)
                    ),
                    unresolved_from_refs=unresolved_from,
                    unresolved_to_refs=unresolved_to,
                    attributes=tuple(sorted(arc.attrib.items())),
                )
            )
    return (
        tuple(footnotes),
        tuple(locators),
        tuple(relationships),
        tuple(dict.fromkeys(warnings)),
    )


def parse_xbrl_instance(source: str | bytes) -> XbrlInstanceData:
    """Parse one native XBRL 2.1 instance XML document.

    DTDs and entity declarations are rejected. The parser extracts source
    structures but does not validate the document against its DTS or schemas.
    """
    raw = source.encode("utf-8") if isinstance(source, str) else source
    if not raw.strip():
        raise ValueError("The XBRL instance document is empty.")
    if _DOCTYPE_OR_ENTITY.search(raw):
        raise ValueError("DTD and entity declarations are not accepted.")
    try:
        root, namespaces, namespace_scopes = _parse_xml_with_namespace_scopes(
            raw
        )
        parents = {
            child: parent for parent in root.iter() for child in list(parent)
        }
    except (ET.ParseError, ValueError) as exc:
        raise ValueError(f"Invalid XBRL instance XML: {exc}") from exc

    root_namespace, root_local = _split_tag(root.tag)
    if root_local != "xbrl":
        raise ValueError("XML root element is not an XBRL instance.")
    warnings: list[str] = []
    if root_namespace != XBRLI_NS:
        warnings.append(
            "The XBRL instance root does not use the standard XBRL instance namespace."
        )

    contexts = _parse_contexts(root, namespaces, namespace_scopes)
    units = _parse_units(root, namespaces, namespace_scopes)
    facts, tuples = _parse_facts_and_tuples(root, parents)
    dts_references = _parse_dts_references(root)
    (
        footnotes,
        footnote_locators,
        footnote_relationships,
        footnote_warnings,
    ) = _parse_footnote_links(root, facts, tuples)
    warnings.extend(footnote_warnings)

    if not contexts:
        warnings.append("The instance contains no XBRL contexts.")
    if any(
        not item.attrib.get("id")
        for item in root.iter(f"{{{XBRLI_NS}}}context")
    ):
        warnings.append("One or more contexts have no id attribute.")
    if any(
        not item.attrib.get("id") for item in root.iter(f"{{{XBRLI_NS}}}unit")
    ):
        warnings.append("One or more units have no id attribute.")
    if not dts_references or not any(
        item.kind == "schema" for item in dts_references
    ):
        warnings.append("The instance contains no schemaRef elements.")
    context_ids = {context.id for context in contexts}
    unit_ids = {unit.id for unit in units}
    if any(
        fact.context_ref not in context_ids
        for fact in facts
        if fact.context_ref is not None
    ):
        warnings.append("One or more facts reference an unresolved context.")
    if any(
        fact.unit_ref not in unit_ids
        for fact in facts
        if fact.unit_ref is not None
    ):
        warnings.append("One or more facts reference an unresolved unit.")
    if any(fact.context_ref is None for fact in facts):
        warnings.append("One or more item facts have no contextRef.")
    if any(
        not item.child_fact_keys and not item.child_tuple_keys
        for item in tuples
    ):
        warnings.append(
            "One or more tuple facts have no extracted child facts."
        )

    duplicate_contexts = len(context_ids) != len(contexts)
    duplicate_units = len(unit_ids) != len(units)
    if duplicate_contexts:
        warnings.append("The instance contains duplicate context IDs.")
    if duplicate_units:
        warnings.append("The instance contains duplicate unit IDs.")
    item_ids = [item.id for item in (*facts, *tuples) if item.id is not None]
    if len(item_ids) != len(set(item_ids)):
        warnings.append(
            "The instance contains duplicate fact or tuple IDs; "
            "footnote locator resolution may be ambiguous."
        )

    return XbrlInstanceData(
        namespace=root_namespace,
        namespace_bindings=tuple(sorted(namespaces.items())),
        root_attributes=tuple(sorted(root.attrib.items())),
        contexts=contexts,
        units=units,
        facts=facts,
        tuples=tuples,
        dts_references=dts_references,
        footnotes=footnotes,
        footnote_locators=footnote_locators,
        footnote_relationships=footnote_relationships,
        warnings=tuple(dict.fromkeys(warnings)),
    )


def extract_xbrl_instance_members(
    archive_bytes: bytes,
    *,
    max_entries: int = 2_000,
    max_uncompressed_bytes: int = 150_000_000,
) -> tuple[tuple[tuple[str, bytes], ...], tuple[str, ...]]:
    """Read XML/XBRL instance candidates from a ZIP without extracting to disk."""
    if max_entries < 1 or max_uncompressed_bytes < 1:
        raise ValueError("XBRL ZIP extraction limits must be positive.")
    try:
        archive = zipfile.ZipFile(io.BytesIO(archive_bytes))
    except (OSError, zipfile.BadZipFile) as exc:
        raise ValueError(f"Invalid XBRL ZIP package: {exc}") from exc

    members: list[tuple[str, bytes]] = []
    warnings: list[str] = []
    with archive:
        infos = [item for item in archive.infolist() if not item.is_dir()]
        if len(infos) > max_entries:
            raise ValueError(
                f"XBRL ZIP entry-count limit exceeded ({len(infos)} > {max_entries})."
            )
        candidates: list[zipfile.ZipInfo] = []
        total_size = 0
        for info in infos:
            name = info.filename
            path = PurePosixPath(name)
            safe = (
                bool(name)
                and "\\" not in name
                and not path.is_absolute()
                and path.as_posix() == name
                and all(part not in {"", ".", ".."} for part in name.split("/"))
            )
            if not safe:
                warnings.append(f"Skipped unsafe XBRL ZIP member {name!r}.")
                continue
            mode = info.external_attr >> 16
            if stat.S_ISLNK(mode):
                warnings.append(f"Skipped symbolic-link ZIP member {name!r}.")
                continue
            if path.suffix.lower() not in _XML_SUFFIXES:
                continue
            candidates.append(info)
            total_size += info.file_size
        if total_size > max_uncompressed_bytes:
            raise ValueError(
                "XBRL ZIP XML members exceed the uncompressed-byte limit."
            )
        for info in candidates:
            try:
                with archive.open(info) as stream:
                    raw = stream.read(info.file_size + 1)
            except (OSError, RuntimeError, zipfile.BadZipFile) as exc:
                raise ValueError(
                    f"Could not read XBRL ZIP member {info.filename!r}: {exc}"
                ) from exc
            if len(raw) != info.file_size:
                raise ValueError(
                    f"XBRL ZIP member {info.filename!r} did not match its declared size."
                )
            members.append((info.filename, raw))
    return tuple(members), tuple(dict.fromkeys(warnings))


__all__ = [
    "XbrlInstanceContext",
    "XbrlInstanceContextContent",
    "XbrlInstanceData",
    "XbrlInstanceDimension",
    "XbrlInstanceDtsReference",
    "XbrlInstanceFact",
    "XbrlInstanceFootnote",
    "XbrlInstanceFootnoteLocator",
    "XbrlInstanceFootnoteRelationship",
    "XbrlInstanceTuple",
    "XbrlInstanceUnit",
    "extract_xbrl_instance_members",
    "parse_xbrl_instance",
]
