"""Conservative inventory of dimensional facts from SEC Inline XBRL."""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal

from quantmind.preprocess.sec_inline_xbrl import InlineXbrlData
from quantmind.preprocess.sec_xbrl_instance import XbrlInstanceData


@dataclass(frozen=True, slots=True)
class SecDimensionalMember:
    """One explicit or typed member attached to an XBRL context."""

    axis: str
    member: str
    kind: str
    location: str
    axis_expanded: str | None = None
    member_expanded: str | None = None


@dataclass(frozen=True, slots=True)
class SecDimensionalFactObservation:
    """One numeric or non-numeric Inline XBRL fact with dimensional context."""

    concept: str
    context_ref: str
    unit_ref: str | None
    raw_value: str
    value: Decimal | None
    decimals: str | None
    precision: str | None
    is_nil: bool
    hidden: bool
    period_start: str | None
    period_end: str | None
    period_instant: str | None
    dimensions: tuple[SecDimensionalMember, ...]
    period_forever: bool = False


@dataclass(frozen=True, slots=True)
class SecDimensionalFactInventory:
    """Unaggregated dimensional facts and diagnostics from one filing."""

    observations: tuple[SecDimensionalFactObservation, ...]
    dimension_axes: tuple[str, ...]
    warnings: tuple[str, ...]


def inventory_inline_dimensional_facts(
    data: InlineXbrlData,
) -> SecDimensionalFactInventory:
    """Inventory facts whose Inline XBRL contexts contain dimensions.

    The function does not decide which axes represent reportable segments,
    aggregate members, or geographic/product dimensions. It performs no
    aggregation, unit conversion, duplicate elimination, or financial
    interpretation. Facts remain linked to their original context IDs.
    """
    contexts = {context.id: context for context in data.contexts}
    observations: list[SecDimensionalFactObservation] = []
    warnings = list(data.warnings)
    missing_context_refs: set[str] = set()
    unit_ids = {unit.id for unit in data.units}
    missing_unit_refs: set[str] = set()

    for fact in data.facts:
        if not fact.context_ref:
            continue
        context = contexts.get(fact.context_ref)
        if context is None:
            missing_context_refs.add(fact.context_ref)
            continue
        if fact.unit_ref and fact.unit_ref not in unit_ids:
            missing_unit_refs.add(fact.unit_ref)
        if not context.dimensions:
            continue
        observations.append(
            SecDimensionalFactObservation(
                concept=fact.concept_qname or fact.name or "",
                context_ref=fact.context_ref,
                unit_ref=fact.unit_ref,
                raw_value=fact.raw_value,
                value=fact.decimal_value,
                decimals=fact.decimals,
                precision=fact.precision,
                is_nil=fact.is_nil,
                hidden=fact.hidden,
                period_start=context.period_start,
                period_end=context.period_end,
                period_instant=context.period_instant,
                period_forever=context.period_forever,
                dimensions=tuple(
                    SecDimensionalMember(
                        axis=dimension.axis,
                        member=dimension.member,
                        kind=dimension.kind,
                        location=dimension.location,
                        axis_expanded=dimension.axis_expanded,
                        member_expanded=dimension.member_expanded,
                    )
                    for dimension in context.dimensions
                ),
            )
        )

    if missing_context_refs:
        warnings.append(
            f"{len(missing_context_refs)} fact context reference(s) could not "
            "be resolved; those facts were not included in the dimensional "
            "inventory."
        )
    if missing_unit_refs:
        warnings.append(
            f"{len(missing_unit_refs)} fact unit reference(s) could not "
            "be resolved; original unit references were retained and unit "
            "comparability is unknown for those facts."
        )
    axes = tuple(
        sorted(
            {
                dimension.axis
                for observation in observations
                for dimension in observation.dimensions
            }
        )
    )
    return SecDimensionalFactInventory(
        observations=tuple(observations),
        dimension_axes=axes,
        warnings=tuple(warnings),
    )


def inventory_native_dimensional_facts(
    data: XbrlInstanceData,
) -> SecDimensionalFactInventory:
    """Inventory native XBRL facts with resolved dimensional contexts.

    The output uses the same conservative observation model as Inline XBRL.
    Native facts have no Inline `hidden` flag, so that field is false; all
    source values, contexts, dimensions and parser warnings remain preserved.
    No aggregation, unit conversion or accounting interpretation occurs.
    """
    contexts = {context.id: context for context in data.contexts}
    observations: list[SecDimensionalFactObservation] = []
    warnings = list(data.warnings)
    missing_context_refs: set[str] = set()
    unit_ids = {unit.id for unit in data.units}
    missing_unit_refs: set[str] = set()

    for fact in data.facts:
        if not fact.context_ref:
            continue
        context = contexts.get(fact.context_ref)
        if context is None:
            missing_context_refs.add(fact.context_ref)
            continue
        if fact.unit_ref and fact.unit_ref not in unit_ids:
            missing_unit_refs.add(fact.unit_ref)
        if not context.dimensions:
            continue
        observations.append(
            SecDimensionalFactObservation(
                concept=fact.concept_qname,
                context_ref=fact.context_ref,
                unit_ref=fact.unit_ref,
                raw_value=fact.raw_value,
                value=fact.decimal_value,
                decimals=fact.decimals,
                precision=fact.precision,
                is_nil=fact.is_nil,
                hidden=False,
                period_start=context.period_start,
                period_end=context.period_end,
                period_instant=context.period_instant,
                period_forever=context.period_forever,
                dimensions=tuple(
                    SecDimensionalMember(
                        axis=dimension.axis,
                        member=dimension.member,
                        kind=dimension.kind,
                        location=dimension.location,
                        axis_expanded=dimension.axis_expanded,
                        member_expanded=dimension.member_expanded,
                    )
                    for dimension in context.dimensions
                ),
            )
        )

    if missing_context_refs:
        warnings.append(
            f"{len(missing_context_refs)} fact context reference(s) could not "
            "be resolved; those facts were not included in the dimensional "
            "inventory."
        )
    if missing_unit_refs:
        warnings.append(
            f"{len(missing_unit_refs)} fact unit reference(s) could not "
            "be resolved; original unit references were retained and unit "
            "comparability is unknown for those facts."
        )
    axes = tuple(
        sorted(
            {
                dimension.axis
                for observation in observations
                for dimension in observation.dimensions
            }
        )
    )
    return SecDimensionalFactInventory(
        observations=tuple(observations),
        dimension_axes=axes,
        warnings=tuple(warnings),
    )
