"""Decimals-aware diagnostics for XBRL calculation relationships.

This module checks arithmetic consistency in source-reported facts. It is
intentionally conservative: it does not infer missing facts, perform unit
conversion, or claim full XBRL conformance.
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
from typing import Any, Iterable

from quantmind.preprocess.sec_taxonomy import TaxonomyRelationship

CALCULATION_ARCROLE = "http://www.xbrl.org/2003/arcrole/summation-item"
CALCULATION_ARCROLES = frozenset(
    {
        CALCULATION_ARCROLE,
        "https://xbrl.org/2023/arcrole/summation-item",
        "http://xbrl.org/2023/arcrole/summation-item",
    }
)


@dataclass(frozen=True, slots=True)
class CalculationFactRecord:
    """A normalized numeric fact and its XBRL aspects."""

    fact_key: str
    concept_qname: str
    context_signature: tuple[Any, ...] | None
    unit_signature: tuple[Any, ...] | None
    value: Decimal | None
    decimals: str | None
    precision: str | None
    is_nil: bool
    source_reference: str | None = None


@dataclass(frozen=True, slots=True)
class CalculationFactCheck:
    """Result for one reported parent fact and its calculation children."""

    parent_fact_key: str
    parent_qname: str
    status: str
    expected_value: Decimal | None
    reported_value: Decimal | None
    difference: Decimal | None
    tolerance: Decimal | None
    child_fact_keys: tuple[str, ...] = ()
    warnings: tuple[str, ...] = ()


@dataclass(frozen=True, slots=True)
class CalculationNetworkCheck:
    """Diagnostics for one role-qualified calculation network."""

    link_role: str | None
    arcrole: str | None
    checks: tuple[CalculationFactCheck, ...]
    warnings: tuple[str, ...] = ()


@dataclass(frozen=True, slots=True)
class CalculationAnalysis:
    """Complete calculation diagnostic result."""

    networks: tuple[CalculationNetworkCheck, ...]
    warnings: tuple[str, ...] = ()


def _decimal(value: object) -> Decimal | None:
    if isinstance(value, Decimal):
        return value if value.is_finite() else None
    if value is None:
        return None
    try:
        result = Decimal(str(value))
    except (InvalidOperation, ValueError):
        return None
    return result if result.is_finite() else None


def _accuracy_interval(fact: CalculationFactRecord) -> Decimal | None:
    """Return the maximum absolute rounding error implied by fact accuracy."""
    for lexical, is_decimals in (
        (fact.decimals, True),
        (fact.precision, False),
    ):
        if lexical is None:
            continue
        if lexical.upper() == "INF":
            return Decimal(0)
        try:
            places = int(lexical)
        except ValueError:
            continue
        if is_decimals:
            exponent = -places
        else:
            if fact.value is None or fact.value == 0:
                return None
            exponent = fact.value.copy_abs().adjusted() - places + 1
        try:
            return Decimal("0.5").scaleb(exponent)
        except (InvalidOperation, OverflowError):
            return None
    return None


def _dimension_signature(
    context: object,
) -> tuple[tuple[str, str, str, str], ...]:
    dimensions = getattr(context, "dimensions", ()) or ()
    records: list[tuple[str, str, str, str]] = []
    for dimension in dimensions:
        axis = (
            getattr(dimension, "axis_expanded", None)
            or getattr(dimension, "axis", None)
            or ""
        )
        member = (
            getattr(dimension, "member_expanded", None)
            or getattr(dimension, "member", None)
            or getattr(dimension, "member_xml", None)
            or ""
        )
        default_kind = (
            "typed" if getattr(dimension, "member_xml", None) else "explicit"
        )
        kind = getattr(dimension, "kind", default_kind)
        location = getattr(dimension, "location", "")
        records.append((str(axis), str(kind), str(member), str(location)))
    return tuple(sorted(records))


def _context_signatures(
    contexts: Iterable[object],
) -> dict[str, tuple[Any, ...]]:
    result: dict[str, tuple[Any, ...]] = {}
    for context in contexts:
        identifier = getattr(context, "id", None)
        if identifier is None:
            continue
        result[str(identifier)] = (
            getattr(context, "entity_scheme", None),
            getattr(context, "entity_identifier", None),
            getattr(context, "period_start", None),
            getattr(context, "period_end", None),
            getattr(context, "period_instant", None),
            bool(getattr(context, "period_forever", False)),
            _dimension_signature(context),
        )
    return result


def _unit_signature(unit: object) -> tuple[Any, ...]:
    measures = (
        getattr(unit, "measures_expanded", None)
        or getattr(unit, "measures", ())
        or ()
    )
    numerator = (
        getattr(unit, "numerator_expanded", None)
        or getattr(unit, "numerator", ())
        or ()
    )
    denominator = (
        getattr(unit, "denominator_expanded", None)
        or getattr(unit, "denominator", ())
        or ()
    )
    if numerator or denominator:
        # XBRL unit measure order is not semantically significant.
        return (
            "divide",
            tuple(sorted(numerator)),
            tuple(sorted(denominator)),
        )
    return ("measure", tuple(sorted(measures)))


def _facts_from_data(data: object) -> tuple[CalculationFactRecord, ...]:
    contexts = _context_signatures(getattr(data, "contexts", ()))
    units = {
        str(unit.id): _unit_signature(unit)
        for unit in getattr(data, "units", ())
        if getattr(unit, "id", None) is not None
    }
    records: list[CalculationFactRecord] = []
    for index, fact in enumerate(getattr(data, "facts", ())):
        context_ref = getattr(fact, "context_ref", None)
        unit_ref = getattr(fact, "unit_ref", None)
        concept = (
            getattr(fact, "concept_qname", None)
            or getattr(fact, "name", None)
            or ""
        )
        key = (
            getattr(fact, "fact_key", None)
            or getattr(fact, "id", None)
            or f"fact:{index}"
        )
        value = _decimal(getattr(fact, "decimal_value", None))
        records.append(
            CalculationFactRecord(
                str(key),
                str(concept),
                (
                    contexts.get(str(context_ref))
                    if context_ref is not None
                    else None
                ),
                units.get(str(unit_ref)) if unit_ref is not None else None,
                value,
                getattr(fact, "decimals", None),
                getattr(fact, "precision", None),
                bool(getattr(fact, "is_nil", False)),
                str(key),
            )
        )
    return tuple(records)


def calculation_facts_from_inline(
    data: object,
) -> tuple[CalculationFactRecord, ...]:
    """Normalize facts, contexts and units from an Inline XBRL document."""
    return _facts_from_data(data)


def calculation_facts_from_instance(
    data: object,
) -> tuple[CalculationFactRecord, ...]:
    """Normalize facts, contexts and units from a native XBRL instance."""
    return _facts_from_data(data)


def _network_relationships(
    relationships: Iterable[TaxonomyRelationship],
) -> dict[tuple[str | None, str | None], tuple[TaxonomyRelationship, ...]]:
    grouped: dict[
        tuple[str | None, str | None], list[TaxonomyRelationship]
    ] = {}
    for relationship in relationships:
        if relationship.arcrole not in CALCULATION_ARCROLES:
            continue
        if relationship.network != "calculation":
            continue
        key = (relationship.link_role, relationship.arcrole)
        grouped.setdefault(key, []).append(relationship)
    return {key: tuple(value) for key, value in grouped.items()}


def _unit_compatible(
    parent: CalculationFactRecord, child: CalculationFactRecord
) -> bool:
    return (
        parent.unit_signature is not None
        and child.unit_signature is not None
        and parent.unit_signature == child.unit_signature
    )


def _check_parent(
    relationships: tuple[TaxonomyRelationship, ...],
    facts: tuple[CalculationFactRecord, ...],
    parent: CalculationFactRecord,
) -> CalculationFactCheck:
    edges = [
        edge
        for edge in relationships
        if edge.from_qname == parent.concept_qname
    ]
    if not edges:
        return CalculationFactCheck(
            parent.fact_key,
            parent.concept_qname,
            "no_child_relationships",
            None,
            parent.value,
            None,
            None,
            warnings=("No child arcs were found for this parent fact.",),
        )
    if parent.is_nil or parent.value is None:
        return CalculationFactCheck(
            parent.fact_key,
            parent.concept_qname,
            "nil_parent_fact",
            None,
            parent.value,
            None,
            None,
        )
    if parent.context_signature is None or parent.unit_signature is None:
        return CalculationFactCheck(
            parent.fact_key,
            parent.concept_qname,
            "missing_parent_aspects",
            None,
            parent.value,
            None,
            None,
        )

    expected = Decimal(0)
    tolerance = _accuracy_interval(parent)
    child_keys: list[str] = []
    missing: list[str] = []
    nil: list[str] = []
    incompatible: list[str] = []
    ambiguous: list[str] = []
    unresolved: list[str] = []
    warnings: list[str] = []

    for edge in edges:
        child_qname = edge.to_qname
        weight = _decimal(edge.weight)
        if not child_qname or weight is None:
            unresolved.append(parent.concept_qname)
            warnings.append(
                "Calculation arc has an unresolved endpoint or invalid weight."
            )
            continue
        candidates = [
            item
            for item in facts
            if item.concept_qname == child_qname
            and item.context_signature == parent.context_signature
        ]
        if not candidates:
            missing.append(child_qname)
            continue
        matching_units = [
            item for item in candidates if _unit_compatible(parent, item)
        ]
        if not matching_units:
            incompatible.append(child_qname)
            continue
        if len(matching_units) > 1:
            ambiguous.append(child_qname)
            continue
        child = matching_units[0]
        child_keys.append(child.fact_key)
        if child.is_nil or child.value is None:
            nil.append(child_qname)
            continue
        expected += child.value * weight
        child_accuracy = _accuracy_interval(child)
        if tolerance is None or child_accuracy is None:
            tolerance = None
        elif tolerance is not None:
            tolerance += abs(weight) * child_accuracy

    if unresolved:
        status = "indeterminate_relationships"
    elif ambiguous:
        status = "ambiguous_child_facts"
    elif nil:
        status = "nil_child_facts"
    elif incompatible:
        status = "incompatible_child_units"
    elif missing:
        status = "missing_child_facts"
    elif tolerance is None:
        status = "indeterminate_accuracy"
    else:
        difference = abs(parent.value - expected)
        status = "consistent" if difference <= tolerance else "inconsistent"
        return CalculationFactCheck(
            parent.fact_key,
            parent.concept_qname,
            status,
            expected,
            parent.value,
            difference,
            tolerance,
            tuple(child_keys),
            tuple(warnings),
        )

    difference = abs(parent.value - expected) if child_keys else None
    return CalculationFactCheck(
        parent.fact_key,
        parent.concept_qname,
        status,
        expected if child_keys else None,
        parent.value,
        difference,
        tolerance,
        tuple(child_keys),
        tuple(warnings),
    )


def check_calculation_relationships(
    relationships: Iterable[TaxonomyRelationship],
    facts: Iterable[CalculationFactRecord],
) -> CalculationAnalysis:
    """Compare parent facts with weighted children by XBRL aspects."""
    fact_records = tuple(facts)
    grouped = _network_relationships(relationships)
    if not grouped:
        return CalculationAnalysis(
            (), ("No summation-item calculation relationships were found.",)
        )
    networks: list[CalculationNetworkCheck] = []
    for (link_role, arcrole), arcs in grouped.items():
        parents = tuple(
            dict.fromkeys(
                fact.concept_qname
                for fact in fact_records
                if any(edge.from_qname == fact.concept_qname for edge in arcs)
            )
        )
        checks = tuple(
            _check_parent(arcs, fact_records, parent_fact)
            for concept in parents
            for parent_fact in fact_records
            if parent_fact.concept_qname == concept
        )
        networks.append(CalculationNetworkCheck(link_role, arcrole, checks))
    return CalculationAnalysis(tuple(networks))


def _effective_calculation_relationships(
    taxonomy: object,
) -> tuple[TaxonomyRelationship, ...]:
    networks = getattr(taxonomy, "relationship_networks", ()) or ()
    effective: list[TaxonomyRelationship] = []
    if networks:
        for network in networks:
            if getattr(network, "network", None) == "calculation":
                effective.extend(getattr(network, "relationships", ()))
    else:
        effective.extend(getattr(taxonomy, "relationships", ()))
    return tuple(effective)


def check_inline_calculations(
    taxonomy: object, data: object
) -> CalculationAnalysis:
    """Run calculation checks for an Inline XBRL filing extraction."""
    return check_calculation_relationships(
        _effective_calculation_relationships(taxonomy),
        calculation_facts_from_inline(data),
    )


def check_instance_calculations(
    taxonomy: object, data: object
) -> CalculationAnalysis:
    """Run calculation checks for a native XBRL instance extraction."""
    return check_calculation_relationships(
        _effective_calculation_relationships(taxonomy),
        calculation_facts_from_instance(data),
    )


__all__ = [
    "CALCULATION_ARCROLE",
    "CALCULATION_ARCROLES",
    "CalculationAnalysis",
    "CalculationFactCheck",
    "CalculationFactRecord",
    "CalculationNetworkCheck",
    "calculation_facts_from_inline",
    "calculation_facts_from_instance",
    "check_calculation_relationships",
    "check_inline_calculations",
    "check_instance_calculations",
]
