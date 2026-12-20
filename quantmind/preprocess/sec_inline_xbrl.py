"""Source-faithful extraction of facts and resources from Inline XBRL HTML."""

from __future__ import annotations

import re
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
from fractions import Fraction
from html.parser import HTMLParser
from typing import Iterator, TypeAlias
from urllib.parse import unquote

from quantmind.preprocess.sec_inline_xbrl_transform import (
    InlineXbrlTransformResult,
    transform_inline_xbrl_value,
)


@dataclass(frozen=True, slots=True)
class InlineXbrlDimension:
    """One explicit or typed dimension attached to an XBRL context."""

    axis: str
    member: str
    kind: str
    location: str
    axis_expanded: str | None = None
    member_expanded: str | None = None


@dataclass(frozen=True, slots=True)
class InlineXbrlContext:
    """Entity, period and dimensional information for one context ID."""

    id: str
    entity_scheme: str | None
    entity_identifier: str | None
    period_start: str | None
    period_end: str | None
    period_instant: str | None
    dimensions: tuple[InlineXbrlDimension, ...]
    period_forever: bool = False


@dataclass(frozen=True, slots=True)
class InlineXbrlUnit:
    """A simple or compound XBRL unit definition."""

    id: str
    measures: tuple[str, ...]
    numerator: tuple[str, ...]
    denominator: tuple[str, ...]
    measures_expanded: tuple[str | None, ...] = ()
    numerator_expanded: tuple[str | None, ...] = ()
    denominator_expanded: tuple[str | None, ...] = ()


@dataclass(frozen=True, slots=True)
class InlineXbrlFact:
    """One fact as tagged in Inline XBRL, with conservative numeric parsing."""

    id: str | None
    name: str | None
    fact_type: str
    context_ref: str | None
    unit_ref: str | None
    raw_value: str
    decimal_value: Decimal | None
    decimals: str | None
    precision: str | None
    scale: int | None
    sign: str | None
    format: str | None
    is_nil: bool
    hidden: bool
    continued_at: str | None
    tuple_ref: str | None
    tuple_id: str | None
    tuple_order: str | None = None
    target: str | None = None
    footnote_refs: tuple[str, ...] = ()
    format_namespace: str | None = None
    transformed_value: str | None = None
    transformation_status: str = "not_requested"
    transformation_warning: str | None = None
    concept_qname: str | None = None


@dataclass(frozen=True, slots=True)
class InlineXbrlFootnote:
    """One Inline XBRL footnote resource and its preserved text value."""

    id: str
    value: str
    role: str
    language: str | None
    title: str | None
    continued_at: str | None
    attributes: tuple[tuple[str, str], ...] = ()


@dataclass(frozen=True, slots=True)
class InlineXbrlLegacyFootnote:
    """A fact-linked footnote resource from an XBRL 2.1 footnoteLink."""

    resource_id: str
    element_id: str | None
    label: str
    value: str
    role: str | None
    language: str | None
    title: str | None
    link_role: str | None
    attributes: tuple[tuple[str, str], ...]
    link_attributes: tuple[tuple[str, str], ...]


@dataclass(frozen=True, slots=True)
class InlineXbrlLegacyFootnoteLocator:
    """One locator and its original XLink attributes in a footnoteLink."""

    locator_id: str
    label: str | None
    href: str | None
    target_id: str | None
    target_kind: str | None
    role: str | None
    title: str | None
    link_role: str | None
    attributes: tuple[tuple[str, str], ...]
    link_attributes: tuple[tuple[str, str], ...]


@dataclass(frozen=True, slots=True)
class InlineXbrlLegacyFootnoteRelationship:
    """An XBRL 2.1 footnoteArc linking fact locators to footnote resources."""

    from_refs: tuple[str, ...]
    to_refs: tuple[str, ...]
    arcrole: str | None
    link_role: str | None
    order: str | None
    from_fact_ids: tuple[str, ...]
    from_tuple_ids: tuple[str, ...]
    to_footnote_resource_ids: tuple[str, ...]
    unresolved_from_refs: tuple[str, ...] = ()
    unresolved_to_refs: tuple[str, ...] = ()
    attributes: tuple[tuple[str, str], ...] = ()
    link_attributes: tuple[tuple[str, str], ...] = ()


@dataclass(frozen=True, slots=True)
class InlineXbrlTuple:
    """Tuple declaration and its explicitly or structurally associated members."""

    id: str | None
    name: str | None
    tuple_id: str | None
    tuple_ref: str | None
    order: str | None
    target: str | None
    hidden: bool
    member_fact_ids: tuple[str, ...] = ()
    member_tuple_ids: tuple[str, ...] = ()


@dataclass(frozen=True, slots=True)
class InlineXbrlRelationship:
    """One Inline XBRL 1.1 relationship between facts and/or footnotes."""

    from_refs: tuple[str, ...]
    to_refs: tuple[str, ...]
    arcrole: str
    link_role: str
    order: str | None
    from_fact_ids: tuple[str, ...]
    to_fact_ids: tuple[str, ...]
    to_footnote_ids: tuple[str, ...]
    unresolved_from_refs: tuple[str, ...] = ()
    unresolved_to_refs: tuple[str, ...] = ()


@dataclass(frozen=True, slots=True)
class InlineXbrlData:
    """Facts, contexts, units and parser diagnostics from one inline document."""

    contexts: tuple[InlineXbrlContext, ...]
    units: tuple[InlineXbrlUnit, ...]
    facts: tuple[InlineXbrlFact, ...]
    warnings: tuple[str, ...]
    footnotes: tuple[InlineXbrlFootnote, ...] = ()
    relationships: tuple[InlineXbrlRelationship, ...] = ()
    tuples: tuple[InlineXbrlTuple, ...] = ()
    legacy_footnotes: tuple[InlineXbrlLegacyFootnote, ...] = ()
    legacy_footnote_locators: tuple[InlineXbrlLegacyFootnoteLocator, ...] = ()
    legacy_footnote_relationships: tuple[
        InlineXbrlLegacyFootnoteRelationship, ...
    ] = ()


@dataclass(slots=True)
class _Node:
    tag: str
    attrs: dict[str, str | None]
    children: list[_Node | str]


_NodeChild: TypeAlias = _Node | str
_VOID_TAGS = {
    "area",
    "base",
    "br",
    "col",
    "embed",
    "hr",
    "img",
    "input",
    "link",
    "meta",
    "param",
    "source",
    "track",
    "wbr",
}
_NUMBER_RE = re.compile(r"^[+-]?(?:\d+(?:\.\d*)?|\.\d+)$")


class _DocumentParser(HTMLParser):
    """Build a small tolerant tree without fetching or expanding external data."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.root = _Node("#document", {}, [])
        self.stack = [self.root]

    def handle_starttag(
        self, tag: str, attrs: list[tuple[str, str | None]]
    ) -> None:
        node = _Node(tag.lower(), dict(attrs), [])
        self.stack[-1].children.append(node)
        if tag.lower() not in _VOID_TAGS:
            self.stack.append(node)

    def handle_startendtag(
        self, tag: str, attrs: list[tuple[str, str | None]]
    ) -> None:
        node = _Node(tag.lower(), dict(attrs), [])
        self.stack[-1].children.append(node)

    def handle_endtag(self, tag: str) -> None:
        target = tag.lower()
        for index in range(len(self.stack) - 1, 0, -1):
            if self.stack[index].tag == target:
                del self.stack[index:]
                return

    def handle_data(self, data: str) -> None:
        if data:
            self.stack[-1].children.append(data)


def _local_name(tag: str) -> str:
    return tag.rsplit(":", 1)[-1].lower()


def _prefix(tag: str) -> str | None:
    return tag.split(":", 1)[0].lower() if ":" in tag else None


def _attribute(node: _Node, name: str) -> str | None:
    return node.attrs.get(name.lower())


def _expanded_qname(
    value: str | None, node: _Node, ancestors: tuple[_Node, ...]
) -> str | None:
    """Resolve a QName using namespace declarations in its element scope."""
    if not value:
        return None
    lexical = value.strip()
    if not lexical:
        return None
    if lexical.startswith("{") and "}" in lexical:
        return lexical
    prefix, separator, local = lexical.partition(":")
    namespace_key = f"xmlns:{prefix.lower()}" if separator else "xmlns"
    for candidate in reversed((*ancestors, node)):
        namespace = candidate.attrs.get(namespace_key)
        if namespace:
            return f"{{{namespace.strip()}}}{local if separator else lexical}"
    return lexical


def _walk(
    node: _Node, ancestors: tuple[_Node, ...] = ()
) -> Iterator[tuple[_Node, tuple[_Node, ...]]]:
    """Yield every node with the ancestors that contain it."""
    yield node, ancestors
    next_ancestors = (*ancestors, node)
    for child in node.children:
        if isinstance(child, _Node):
            yield from _walk(child, next_ancestors)


def _descendants(node: _Node, local_name: str) -> list[_Node]:
    return [
        item
        for item, _ in _walk(node)
        if item is not node and _local_name(item.tag) == local_name
    ]


def _first_descendant(node: _Node, local_name: str) -> _Node | None:
    matches = _descendants(node, local_name)
    return matches[0] if matches else None


def _node_text(
    node: _Node,
    *,
    exclude_ix: bool = True,
    inline_prefixes: set[str] | frozenset[str] = frozenset({"ix", "i"}),
) -> str:
    """Collect textual descendants while preserving source whitespace."""
    pieces: list[str] = []
    for child in node.children:
        if isinstance(child, str):
            pieces.append(child)
            continue
        if (
            exclude_ix
            and _local_name(child.tag) == "exclude"
            and _prefix(child.tag) in inline_prefixes
        ):
            continue
        pieces.append(
            _node_text(
                child,
                exclude_ix=exclude_ix,
                inline_prefixes=inline_prefixes,
            )
        )
    return "".join(pieces).replace("\xa0", " ")


def _collect_inline_prefixes(root: _Node) -> set[str]:
    prefixes = {"ix"}
    for node, _ in _walk(root):
        for key, value in node.attrs.items():
            if key.startswith("xmlns:") and value:
                if "inlinexbrl" in value.lower():
                    prefixes.add(key.split(":", 1)[1].lower())
    return prefixes


def _is_inline(node: _Node, local: str, inline_prefixes: set[str]) -> bool:
    return (
        _local_name(node.tag) == local and _prefix(node.tag) in inline_prefixes
    )


def _simple_decimal(value: str) -> Decimal | None:
    normalized = value.strip().replace("\u2212", "-")
    if not _NUMBER_RE.fullmatch(normalized):
        return None
    try:
        result = Decimal(normalized)
    except InvalidOperation:
        return None
    return result if result.is_finite() else None


def _exact_fraction_decimal(
    numerator: Decimal, denominator: Decimal
) -> Decimal | None:
    """Return an exact finite Decimal for a rational with a 2/5 denominator."""
    if denominator == 0:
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
    scaled_numerator = ratio.numerator
    scaled_numerator *= 2 ** (scale - twos)
    scaled_numerator *= 5 ** (scale - fives)
    return Decimal(scaled_numerator).scaleb(-scale)


def _transformed_decimal(
    value: str, format_name: str | None, scale: int | None, sign: str | None
) -> Decimal | None:
    """Parse only numeric forms that can be interpreted without guessing."""
    lexical = value.strip().replace("\xa0", " ").replace("\u202f", " ")
    fmt = (format_name or "").rsplit(":", 1)[-1].lower()
    fmt = fmt.replace("-", "").replace("_", "")
    parsed: Decimal | None

    if not fmt:
        parsed = _simple_decimal(lexical)
    elif fmt.endswith("fixedzero"):
        parsed = Decimal(0)
    elif fmt.endswith("numdotdecimal"):
        candidate = lexical.replace(" ", "")
        valid = re.fullmatch(
            r"(?:[0-9]+|[0-9]{1,3}(?:,[0-9]{3})+)(?:\.[0-9]+)?",
            candidate,
        )
        parsed = _simple_decimal(candidate.replace(",", "")) if valid else None
    elif fmt.endswith("numcommadecimal"):
        candidate = lexical.replace(" ", "")
        valid = re.fullmatch(
            r"(?:[0-9]+|[0-9]{1,3}(?:\.[0-9]{3})+)(?:,[0-9]+)?",
            candidate,
        )
        parsed = (
            _simple_decimal(candidate.replace(".", "").replace(",", "."))
            if valid
            else None
        )
    else:
        # Dates, booleans, percentages, words and unimplemented registry
        # transforms are retained lexically but not coerced into a Decimal.
        return None

    if parsed is None:
        return None
    if sign == "-":
        parsed = -abs(parsed)
    elif sign == "+":
        parsed = abs(parsed)
    if scale is not None:
        parsed *= Decimal(10) ** scale
    return parsed if parsed.is_finite() else None


def _read_contexts(
    root: _Node,
) -> tuple[InlineXbrlContext, ...]:
    contexts: list[InlineXbrlContext] = []
    for node, outer_ancestors in _walk(root):
        if _local_name(node.tag) != "context":
            continue
        context_id = _attribute(node, "id")
        if not context_id:
            continue
        entity = _first_descendant(node, "entity")
        identifier = _first_descendant(entity, "identifier") if entity else None
        period = _first_descendant(node, "period")
        period_values: dict[str, str | None] = {
            "startdate": None,
            "enddate": None,
            "instant": None,
        }
        if period is not None:
            for child, _ in _walk(period):
                local = _local_name(child.tag)
                if local in period_values and period_values[local] is None:
                    period_values[local] = _node_text(child).strip()

        dimensions: list[InlineXbrlDimension] = []
        for member, ancestors in _walk(node, outer_ancestors):
            local = _local_name(member.tag)
            if local not in {"explicitmember", "typedmember"}:
                continue
            axis = _attribute(member, "dimension")
            if not axis:
                continue
            location = "context"
            for ancestor in reversed(ancestors):
                ancestor_local = _local_name(ancestor.tag)
                if ancestor_local in {"segment", "scenario"}:
                    location = ancestor_local
                    break
            dimensions.append(
                InlineXbrlDimension(
                    axis=axis,
                    member=_node_text(member).strip(),
                    kind="explicit" if local == "explicitmember" else "typed",
                    location=location,
                    axis_expanded=_expanded_qname(axis, member, ancestors),
                    member_expanded=(
                        _expanded_qname(_node_text(member).strip(), member, ancestors)
                        if local == "explicitmember"
                        else None
                    ),
                )
            )
        contexts.append(
            InlineXbrlContext(
                id=context_id,
                entity_scheme=(
                    _attribute(identifier, "scheme") if identifier else None
                ),
                entity_identifier=(
                    _node_text(identifier).strip() if identifier else None
                ),
                period_start=period_values["startdate"],
                period_end=period_values["enddate"],
                period_instant=period_values["instant"],
                dimensions=tuple(dimensions),
                period_forever=(
                    _first_descendant(period, "forever") is not None
                    if period is not None
                    else False
                ),
            )
        )
    return tuple(contexts)


def _read_units(root: _Node) -> tuple[InlineXbrlUnit, ...]:
    units: list[InlineXbrlUnit] = []
    for node, ancestors in _walk(root):
        if _local_name(node.tag) != "unit":
            continue
        unit_id = _attribute(node, "id")
        if not unit_id:
            continue
        divide = _first_descendant(node, "divide")
        if divide is None:
            measure_nodes = [
                (item, item_ancestors)
                for item, item_ancestors in _walk(node, ancestors)
                if item is not node and _local_name(item.tag) == "measure"
            ]
            measures = tuple(
                _node_text(item).strip()
                for item, _ in measure_nodes
                if _node_text(item).strip()
            )
            expanded = tuple(
                _expanded_qname(_node_text(item).strip(), item, item_ancestors)
                for item, item_ancestors in measure_nodes
                if _node_text(item).strip()
            )
            units.append(
                InlineXbrlUnit(unit_id, measures, (), (), expanded)
            )
            continue
        numerator_node = _first_descendant(divide, "unitnumerator")
        denominator_node = _first_descendant(divide, "unitdenominator")
        numerator_nodes = (
            [
                (item, item_ancestors)
                for item, item_ancestors in _walk(
                    numerator_node, (*ancestors, node, divide)
                )
                if item is not numerator_node and _local_name(item.tag) == "measure"
            ]
            if numerator_node
            else []
        )
        denominator_nodes = (
            [
                (item, item_ancestors)
                for item, item_ancestors in _walk(
                    denominator_node, (*ancestors, node, divide)
                )
                if item is not denominator_node and _local_name(item.tag) == "measure"
            ]
            if denominator_node
            else []
        )
        numerator = tuple(_node_text(item).strip() for item, _ in numerator_nodes)
        denominator = tuple(_node_text(item).strip() for item, _ in denominator_nodes)
        numerator_expanded = tuple(
            _expanded_qname(_node_text(item).strip(), item, item_ancestors)
            for item, item_ancestors in numerator_nodes
        )
        denominator_expanded = tuple(
            _expanded_qname(_node_text(item).strip(), item, item_ancestors)
            for item, item_ancestors in denominator_nodes
        )
        units.append(
            InlineXbrlUnit(
                unit_id, (), numerator, denominator, (),
                numerator_expanded, denominator_expanded,
            )
        )
    return tuple(units)


def _continuation_index(
    root: _Node, inline_prefixes: set[str]
) -> dict[str, _Node]:
    """Index the document's inline continuation elements by their IDs."""
    continuations: dict[str, _Node] = {}
    for node, _ in _walk(root):
        if _is_inline(node, "continuation", inline_prefixes):
            continuation_id = _attribute(node, "id")
            if continuation_id:
                continuations[continuation_id] = node
    return continuations


def _continued_text(
    node: _Node,
    continuation_index: dict[str, _Node],
    inline_prefixes: set[str],
) -> str:
    """Read a fact value and its continuation chain, guarding cycles."""
    value = _node_text(node, inline_prefixes=inline_prefixes)
    reference = _attribute(node, "continuedat")
    seen: set[str] = set()
    for _ in range(50):
        if not reference:
            break
        if reference in seen:
            break
        seen.add(reference)
        continuation = continuation_index.get(reference)
        if continuation is None:
            break
        value += _node_text(
            continuation, inline_prefixes=inline_prefixes
        )
        reference = _attribute(continuation, "continuedat")
    return value.strip()


def _xlink_attribute(node: _Node, name: str) -> str | None:
    """Read an XLink attribute while tolerating unprefixed serialized forms."""
    return _attribute(node, f"xlink:{name}") or _attribute(node, name)


def _read_legacy_footnotes(
    root: _Node,
    facts: tuple[InlineXbrlFact, ...],
    *,
    tuple_ids: frozenset[str] = frozenset(),
) -> tuple[
    tuple[InlineXbrlLegacyFootnote, ...],
    tuple[InlineXbrlLegacyFootnoteLocator, ...],
    tuple[InlineXbrlLegacyFootnoteRelationship, ...],
    tuple[str, ...],
]:
    """Extract XBRL 2.1 footnoteLink resources, locators and arcs."""
    fact_ids = {fact.id for fact in facts if fact.id is not None}
    target_ids = fact_ids | set(tuple_ids)
    footnotes: list[InlineXbrlLegacyFootnote] = []
    locators_out: list[InlineXbrlLegacyFootnoteLocator] = []
    relationships: list[InlineXbrlLegacyFootnoteRelationship] = []
    warnings: list[str] = []
    resource_counter = 0
    locator_counter = 0

    for link_node, _ in _walk(root):
        if (
            _local_name(link_node.tag) != "footnotelink"
            or _xlink_attribute(link_node, "type") != "extended"
        ):
            continue

        link_role = _xlink_attribute(link_node, "role")
        link_attributes = tuple(sorted(link_node.attrs.items()))
        locators: dict[str, list[tuple[str, str]]] = {}
        locator_labels: set[str] = set()
        resources: dict[str, list[str]] = {}

        for child in link_node.children:
            if not isinstance(child, _Node):
                continue
            local = _local_name(child.tag)
            label = _xlink_attribute(child, "label")
            xlink_type = _xlink_attribute(child, "type")
            if local == "loc" and (
                xlink_type == "locator" or _prefix(child.tag) == "link"
            ):
                if not label:
                    warnings.append(
                        "A legacy footnote locator has no XLink label."
                    )
                    continue
                locator_labels.add(label)
                href = _xlink_attribute(child, "href")
                fragment = (
                    unquote(href[1:])
                    if href and href.startswith("#")
                    else None
                )
                target_id = fragment if fragment in target_ids else None
                if target_id is None:
                    target_kind = None
                elif target_id in fact_ids:
                    target_kind = "item_fact"
                else:
                    target_kind = "tuple"
                locator_counter += 1
                locators_out.append(
                    InlineXbrlLegacyFootnoteLocator(
                        locator_id=f"legacy-footnote-locator-{locator_counter}",
                        label=label,
                        href=href,
                        target_id=target_id,
                        target_kind=target_kind,
                        role=_xlink_attribute(child, "role"),
                        title=_xlink_attribute(child, "title"),
                        link_role=link_role,
                        attributes=tuple(sorted(child.attrs.items())),
                        link_attributes=link_attributes,
                    )
                )
                if target_id is not None and target_kind is not None:
                    locators.setdefault(label, []).append(
                        (target_id, target_kind)
                    )
                continue

            if local != "footnote" or (
                xlink_type != "resource" and _prefix(child.tag) != "link"
            ):
                continue
            if not label:
                warnings.append(
                    "A legacy footnote resource has no XLink label."
                )
                continue
            resource_counter += 1
            resource_id = f"legacy-footnote-{resource_counter}"
            resource = InlineXbrlLegacyFootnote(
                resource_id=resource_id,
                element_id=_attribute(child, "id"),
                label=label,
                value=_node_text(child, exclude_ix=False).strip(),
                role=_xlink_attribute(child, "role"),
                language=_attribute(child, "xml:lang"),
                title=_xlink_attribute(child, "title"),
                link_role=link_role,
                attributes=tuple(sorted(child.attrs.items())),
                link_attributes=link_attributes,
            )
            footnotes.append(resource)
            resources.setdefault(label, []).append(resource_id)

        for arc in link_node.children:
            if not isinstance(arc, _Node):
                continue
            if _local_name(arc.tag) != "footnotearc":
                continue
            if _xlink_attribute(arc, "type") not in {None, "arc"}:
                continue
            from_refs = tuple(
                (_xlink_attribute(arc, "from") or "").split()
            )
            to_refs = tuple((_xlink_attribute(arc, "to") or "").split())
            resolved_from_facts = tuple(
                target_id
                for reference in from_refs
                for target_id, kind in locators.get(reference, ())
                if kind == "item_fact"
            )
            resolved_from_tuples = tuple(
                target_id
                for reference in from_refs
                for target_id, kind in locators.get(reference, ())
                if kind == "tuple"
            )
            resolved_to = tuple(
                resource_id
                for reference in to_refs
                for resource_id in resources.get(reference, ())
            )
            unresolved_from = tuple(
                reference
                for reference in from_refs
                if reference not in locator_labels
                or not locators.get(reference)
            )
            unresolved_to = tuple(
                reference
                for reference in to_refs
                if reference not in resources
            )
            if unresolved_from or unresolved_to:
                warnings.append(
                    "A legacy footnoteArc contains unresolved endpoint labels."
                )
            relationships.append(
                InlineXbrlLegacyFootnoteRelationship(
                    from_refs=from_refs,
                    to_refs=to_refs,
                    arcrole=_xlink_attribute(arc, "arcrole"),
                    link_role=link_role,
                    order=_attribute(arc, "order"),
                    from_fact_ids=tuple(
                        dict.fromkeys(resolved_from_facts)
                    ),
                    from_tuple_ids=tuple(
                        dict.fromkeys(resolved_from_tuples)
                    ),
                    to_footnote_resource_ids=tuple(dict.fromkeys(resolved_to)),
                    unresolved_from_refs=unresolved_from,
                    unresolved_to_refs=unresolved_to,
                    attributes=tuple(sorted(arc.attrs.items())),
                    link_attributes=link_attributes,
                )
            )

    return (
        tuple(footnotes),
        tuple(locators_out),
        tuple(relationships),
        tuple(dict.fromkeys(warnings)),
    )


def _format_namespace(
    node: _Node,
    ancestors: tuple[_Node, ...],
    format_name: str | None,
) -> str | None:
    """Resolve the namespace prefix used by an Inline XBRL format QName."""
    if not format_name or ":" not in format_name:
        return None
    prefix = format_name.split(":", 1)[0].lower()
    for candidate in reversed((*ancestors, node)):
        namespace = candidate.attrs.get(f"xmlns:{prefix}")
        if namespace:
            return namespace.strip()
    return None


def _parse_facts(
    root: _Node, inline_prefixes: set[str]
) -> tuple[InlineXbrlFact, ...]:
    nodes = list(_walk(root))
    continuations = _continuation_index(root, inline_prefixes)
    facts: list[InlineXbrlFact] = []
    for node, ancestors in nodes:
        local = _local_name(node.tag)
        if local not in {"nonfraction", "nonnumeric", "fraction"}:
            continue
        if _prefix(node.tag) not in inline_prefixes:
            continue

        format_name = _attribute(node, "format")
        format_namespace = _format_namespace(
            node, ancestors, format_name
        )
        scale_text = _attribute(node, "scale")
        scale: int | None = None
        scale_valid = True
        if scale_text is not None:
            try:
                scale = int(scale_text)
            except ValueError:
                scale_valid = False
            if scale is not None and abs(scale) > 100:
                scale_valid = False
        sign = _attribute(node, "sign")
        numerator: str | None = None
        denominator: str | None = None
        transformation: InlineXbrlTransformResult | None = None
        if local == "fraction":
            numerator_node = _first_descendant(node, "numerator")
            denominator_node = _first_descendant(node, "denominator")
            numerator = (
                _node_text(numerator_node).strip() if numerator_node else None
            )
            denominator = (
                _node_text(denominator_node).strip()
                if denominator_node
                else None
            )
            raw_value = (
                f"{numerator}/{denominator}"
                if numerator is not None and denominator is not None
                else _node_text(node).strip()
            )
            parsed_numerator = _simple_decimal(numerator or "")
            parsed_denominator = _simple_decimal(denominator or "")
            decimal_value = None
            if (
                parsed_numerator is not None
                and parsed_denominator is not None
                and sign in {None, "-", "+"}
            ):
                decimal_value = _exact_fraction_decimal(
                    parsed_numerator, parsed_denominator
                )
                if decimal_value is not None and sign == "-":
                    decimal_value = -abs(decimal_value)
            transformation_status = (
                "fraction_exact"
                if decimal_value is not None
                else "fraction_unconverted"
            )
        else:
            raw_value = _continued_text(node, continuations, inline_prefixes)
            if scale_valid and sign in {None, "-", "+"}:
                transformation = transform_inline_xbrl_value(
                    raw_value,
                    format_name,
                    format_namespace,
                    scale=scale if local == "nonfraction" else None,
                    sign=sign if local == "nonfraction" else None,
                )
                decimal_value = (
                    transformation.decimal_value
                    if local == "nonfraction"
                    else None
                )
                transformation_status = transformation.status
            elif not scale_valid:
                decimal_value = None
                transformation_status = "invalid_scale"
                transformation = InlineXbrlTransformResult(
                    None,
                    None,
                    transformation_status,
                    "The Inline XBRL scale attribute is invalid or outside the safety limit.",
                )
            else:
                decimal_value = None
                transformation_status = "invalid_sign"
                transformation = InlineXbrlTransformResult(
                    None,
                    None,
                    transformation_status,
                    "The Inline XBRL sign attribute must be '+' or '-'.",
                )

        is_nil = (_attribute(node, "xsi:nil") or "").lower() in {
            "true",
            "1",
        } or (_attribute(node, "nil") or "").lower() in {"true", "1"}
        if is_nil:
            decimal_value = None
            transformation_status = "nil"
            transformation = None
        hidden = any(
            _is_inline(ancestor, "hidden", inline_prefixes)
            for ancestor in ancestors
        )
        facts.append(
            InlineXbrlFact(
                id=_attribute(node, "id"),
                name=_attribute(node, "name"),
                fact_type=local,
                context_ref=_attribute(node, "contextref"),
                unit_ref=_attribute(node, "unitref"),
                raw_value=raw_value,
                decimal_value=decimal_value,
                decimals=_attribute(node, "decimals"),
                precision=_attribute(node, "precision"),
                scale=scale,
                sign=sign,
                format=format_name,
                is_nil=is_nil,
                hidden=hidden,
                continued_at=_attribute(node, "continuedat"),
                tuple_ref=_attribute(node, "tupleref"),
                tuple_id=_attribute(node, "tupleid"),
                tuple_order=_attribute(node, "order"),
                target=_attribute(node, "target"),
                footnote_refs=tuple(
                    (_attribute(node, "footnoterefs") or "").split()
                ),
                format_namespace=format_namespace,
                transformed_value=(
                    transformation.transformed_value
                    if transformation is not None
                    else None
                ),
                transformation_status=transformation_status,
                transformation_warning=(
                    transformation.warning
                    if transformation is not None
                    else None
                ),
                concept_qname=_expanded_qname(
                    _attribute(node, "name"), node, ancestors
                ),
            )
        )
    return tuple(facts)


def _read_footnotes(
    root: _Node, inline_prefixes: set[str]
) -> tuple[InlineXbrlFootnote, ...]:
    """Extract Inline XBRL 1.1 footnote resources and continuation text."""
    continuations = _continuation_index(root, inline_prefixes)
    footnotes: list[InlineXbrlFootnote] = []
    for node, ancestors in _walk(root):
        if not _is_inline(node, "footnote", inline_prefixes):
            continue
        footnote_id = _attribute(node, "id")
        if not footnote_id:
            continue
        language = _attribute(node, "xml:lang")
        if language is None:
            for ancestor in reversed(ancestors):
                language = _attribute(ancestor, "xml:lang")
                if language is not None:
                    break
        attributes = tuple(
            sorted(
                (key, value)
                for key, value in node.attrs.items()
                if ":" in key and value is not None
            )
        )
        footnotes.append(
            InlineXbrlFootnote(
                id=footnote_id,
                value=_continued_text(node, continuations, inline_prefixes),
                role=(
                    _attribute(node, "footnoterole")
                    or "http://www.xbrl.org/2003/role/footnote"
                ),
                language=language,
                title=_attribute(node, "title"),
                continued_at=_attribute(node, "continuedat"),
                attributes=attributes,
            )
        )
    return tuple(footnotes)


def _read_tuples(
    root: _Node,
    inline_prefixes: set[str],
) -> tuple[tuple[InlineXbrlTuple, ...], tuple[str, ...]]:
    """Extract tuple declarations and their structurally associated members."""
    nodes = list(_walk(root))
    tuple_nodes = [
        (node, ancestors)
        for node, ancestors in nodes
        if _is_inline(node, "tuple", inline_prefixes)
    ]
    tuples: list[InlineXbrlTuple] = []
    for tuple_node, ancestors in tuple_nodes:
        tuple_id = _attribute(tuple_node, "tupleid")
        member_fact_ids: list[str] = []
        member_tuple_ids: list[str] = []
        for descendant, descendant_ancestors in nodes:
            if descendant is tuple_node:
                continue
            is_descendant = tuple_node in descendant_ancestors
            if _is_inline(descendant, "tuple", inline_prefixes):
                child_tuple_ref = _attribute(descendant, "tupleref")
                nearest_tuple = next(
                    (
                        item
                        for item in reversed(descendant_ancestors)
                        if _is_inline(item, "tuple", inline_prefixes)
                    ),
                    None,
                )
                is_member = (
                    (is_descendant and nearest_tuple is tuple_node)
                    or (
                        tuple_id is not None
                        and child_tuple_ref == tuple_id
                    )
                )
                if is_member:
                    child_id = _attribute(descendant, "id")
                    if child_id:
                        member_tuple_ids.append(child_id)
                continue
            if (
                _local_name(descendant.tag)
                not in {"nonfraction", "nonnumeric", "fraction"}
                or _prefix(descendant.tag) not in inline_prefixes
            ):
                continue
            fact_tuple_ref = _attribute(descendant, "tupleref")
            nearest_tuple = next(
                (
                    item
                    for item in reversed(descendant_ancestors)
                    if _is_inline(item, "tuple", inline_prefixes)
                ),
                None,
            )
            is_member = (
                is_descendant
                and nearest_tuple is tuple_node
                and fact_tuple_ref is None
            ) or (
                tuple_id is not None and fact_tuple_ref == tuple_id
            )
            if is_member:
                fact_id = _attribute(descendant, "id")
                if fact_id:
                    member_fact_ids.append(fact_id)
        hidden = any(
            _is_inline(ancestor, "hidden", inline_prefixes)
            for ancestor in ancestors
        )
        tuples.append(
            InlineXbrlTuple(
                id=_attribute(tuple_node, "id"),
                name=_attribute(tuple_node, "name"),
                tuple_id=tuple_id,
                tuple_ref=_attribute(tuple_node, "tupleref"),
                order=_attribute(tuple_node, "order"),
                target=_attribute(tuple_node, "target"),
                hidden=hidden,
                member_fact_ids=tuple(dict.fromkeys(member_fact_ids)),
                member_tuple_ids=tuple(dict.fromkeys(member_tuple_ids)),
            )
        )

    declared_tuple_ids = {
        item.tuple_id for item in tuples if item.tuple_id is not None
    }
    unresolved = {
        reference
        for node, _ in nodes
        if (
            _is_inline(node, "tuple", inline_prefixes)
            or _is_inline(node, "nonfraction", inline_prefixes)
            or _is_inline(node, "nonnumeric", inline_prefixes)
            or _is_inline(node, "fraction", inline_prefixes)
        )
        for reference in (_attribute(node, "tupleref"),)
        if reference is not None and reference not in declared_tuple_ids
    }
    warnings: list[str] = []
    if unresolved:
        warnings.append(
            f"{len(unresolved)} distinct tupleRef values do not match a tupleID."
        )
    return tuple(tuples), tuple(warnings)


def _read_relationships(
    root: _Node,
    inline_prefixes: set[str],
    facts: tuple[InlineXbrlFact, ...],
    footnotes: tuple[InlineXbrlFootnote, ...],
    tuples: tuple[InlineXbrlTuple, ...],
) -> tuple[tuple[InlineXbrlRelationship, ...], tuple[str, ...]]:
    """Resolve Inline XBRL 1.1 fromRefs/toRefs against facts and footnotes."""
    fact_ids = {
        fact.id for fact in facts if fact.id is not None
    } | {item.id for item in tuples if item.id is not None}
    footnote_ids = {item.id for item in footnotes}
    relationships: list[InlineXbrlRelationship] = []
    warnings: list[str] = []
    for node, _ in _walk(root):
        if not _is_inline(node, "relationship", inline_prefixes):
            continue
        from_refs = tuple((_attribute(node, "fromrefs") or "").split())
        to_refs = tuple((_attribute(node, "torefs") or "").split())
        if not from_refs or not to_refs:
            warnings.append(
                "An ix:relationship is missing fromRefs or toRefs."
            )
        resolved_from = tuple(
            ref for ref in from_refs if ref in fact_ids
        )
        resolved_to_facts = tuple(
            ref for ref in to_refs if ref in fact_ids
        )
        resolved_to_footnotes = tuple(
            ref for ref in to_refs if ref in footnote_ids
        )
        unresolved_from = tuple(
            ref for ref in from_refs if ref not in fact_ids
        )
        unresolved_to = tuple(
            ref
            for ref in to_refs
            if ref not in fact_ids and ref not in footnote_ids
        )
        if unresolved_from or unresolved_to:
            warnings.append(
                "An ix:relationship contains unresolved endpoint references."
            )
        if resolved_to_footnotes and resolved_to_facts:
            warnings.append(
                "An ix:relationship mixes footnote and fact targets."
            )
        relationships.append(
            InlineXbrlRelationship(
                from_refs=from_refs,
                to_refs=to_refs,
                arcrole=(
                    _attribute(node, "arcrole")
                    or "http://www.xbrl.org/2003/arcrole/fact-footnote"
                ),
                link_role=(
                    _attribute(node, "linkrole")
                    or "http://www.xbrl.org/2003/role/link"
                ),
                order=_attribute(node, "order"),
                from_fact_ids=resolved_from,
                to_fact_ids=resolved_to_facts,
                to_footnote_ids=resolved_to_footnotes,
                unresolved_from_refs=unresolved_from,
                unresolved_to_refs=unresolved_to,
            )
        )
    return tuple(relationships), tuple(dict.fromkeys(warnings))


def _continuation_warnings(
    root: _Node,
    inline_prefixes: set[str],
    facts: tuple[InlineXbrlFact, ...],
    footnotes: tuple[InlineXbrlFootnote, ...],
) -> tuple[str, ...]:
    """Report missing, cyclic, or overlong continuation chains."""
    index = _continuation_index(root, inline_prefixes)
    references = {
        reference
        for item in (*facts, *footnotes)
        for reference in (item.continued_at,)
        if reference is not None
    }
    missing: set[str] = set()
    cyclic: set[str] = set()
    overlong: set[str] = set()
    for initial in references:
        current: str | None = initial
        seen: set[str] = set()
        for _ in range(50):
            if current is None:
                break
            if current in seen:
                cyclic.add(initial)
                break
            seen.add(current)
            node = index.get(current)
            if node is None:
                missing.add(current)
                break
            current = _attribute(node, "continuedat")
        else:
            if current is not None:
                overlong.add(initial)
    warnings: list[str] = []
    if missing:
        warnings.append(
            f"{len(missing)} continuation IDs could not be resolved."
        )
    if cyclic:
        warnings.append(
            f"{len(cyclic)} continuation chains contain cycles."
        )
    if overlong:
        warnings.append(
            f"{len(overlong)} continuation chains exceed the 50-link safety limit."
        )
    return tuple(warnings)


def parse_inline_xbrl(source: str | bytes) -> InlineXbrlData:
    """Extract Inline XBRL facts, contexts and units from an SEC filing document.

    The parser preserves lexical values and XBRL attributes. Decimal coercion
    is intentionally limited to unformatted decimal strings and the common
    num-dot-decimal / num-comma-decimal transformations. Other formats remain
    available in raw_value and format without speculative conversion.
    """
    if isinstance(source, bytes):
        text = source.decode("utf-8", errors="replace")
    else:
        text = source
    if not text.strip():
        return InlineXbrlData((), (), (), ("The filing document is empty.",))

    parser = _DocumentParser()
    parser.feed(text)
    parser.close()
    inline_prefixes = _collect_inline_prefixes(parser.root)
    contexts = _read_contexts(parser.root)
    units = _read_units(parser.root)
    facts = _parse_facts(parser.root, inline_prefixes)
    footnotes = _read_footnotes(parser.root, inline_prefixes)
    tuples, tuple_warnings = _read_tuples(parser.root, inline_prefixes)
    (
        legacy_footnotes,
        legacy_footnote_locators,
        legacy_footnote_relationships,
        legacy_footnote_warnings,
    ) = _read_legacy_footnotes(
        parser.root,
        facts,
        tuple_ids=frozenset(
            item.id for item in tuples if item.id is not None
        ),
    )
    relationships, relationship_warnings = _read_relationships(
        parser.root, inline_prefixes, facts, footnotes, tuples
    )

    warnings: list[str] = [
        *tuple_warnings,
        *relationship_warnings,
        *legacy_footnote_warnings,
        *_continuation_warnings(
            parser.root, inline_prefixes, facts, footnotes
        ),
    ]
    if not facts:
        warnings.append("No Inline XBRL facts were found in the document.")
    if not contexts:
        warnings.append("No XBRL contexts were found in the document.")
    if not units and any(fact.unit_ref for fact in facts):
        warnings.append("Facts reference units but no XBRL units were found.")
    context_ids = {context.id for context in contexts}
    unit_ids = {unit.id for unit in units}
    if any(
        fact.context_ref and fact.context_ref not in context_ids
        for fact in facts
    ):
        warnings.append("One or more facts reference an unresolved context.")
    if any(fact.unit_ref and fact.unit_ref not in unit_ids for fact in facts):
        warnings.append("One or more facts reference an unresolved unit.")
    transformation_counts: dict[str, int] = {}
    for fact in facts:
        if fact.transformation_status in {
            "unsupported_namespace",
            "unknown_format",
            "invalid_input",
            "unresolved_namespace",
            "invalid_scale",
            "invalid_sign",
            "invalid_numeric_modifier",
        }:
            transformation_counts[fact.transformation_status] = (
                transformation_counts.get(fact.transformation_status, 0) + 1
            )
    if transformation_counts:
        summary = ", ".join(
            f"{status}={count}"
            for status, count in sorted(transformation_counts.items())
        )
        warnings.append(
            "Inline XBRL transformations were not fully applied: " + summary
        )
    footnote_ids = {footnote.id for footnote in footnotes}
    unresolved_legacy = {
        ref
        for fact in facts
        for ref in fact.footnote_refs
        if ref not in footnote_ids
    }
    if unresolved_legacy:
        warnings.append(
            f"{len(unresolved_legacy)} legacy footnoteRefs do not match a footnote."
        )
    return InlineXbrlData(
        contexts=contexts,
        units=units,
        facts=facts,
        warnings=tuple(dict.fromkeys(warnings)),
        footnotes=footnotes,
        relationships=relationships,
        tuples=tuples,
        legacy_footnotes=legacy_footnotes,
        legacy_footnote_locators=legacy_footnote_locators,
        legacy_footnote_relationships=legacy_footnote_relationships,
    )
