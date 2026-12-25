"""Bridge normalized accounting inputs into a traceable Greenwald EPV."""

from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from quantmind.knowledge.greenwald import (
    EarningsAdjustment,
    EarningsPowerValuation,
    GreenwaldAccountingNormalization,
    GreenwaldNormalizedMetric,
    _share_count_unit,
)

_REQUIRED_ASSUMPTIONS = {
    "normalized_tax_rate",
    "maintenance_capex_after_tax",
    "capitalization_rate",
    "net_debt",
    "diluted_shares",
}

_DIMENSIONLESS_UNITS = {"1", "ratio", "dimensionless"}


class GreenwaldEarningsPowerBridge(BaseModel):
    """EPV calculation plus the normalization lineage it consumes."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    item_type: Literal["greenwald_earnings_power_bridge"] = (
        "greenwald_earnings_power_bridge"
    )
    metric_name: str = Field(min_length=1)
    period: str = Field(min_length=1)
    unit: str = Field(min_length=1)
    valuation: EarningsPowerValuation
    # Optional for backwards compatibility with previously serialized bridges.
    normalized_metric: GreenwaldNormalizedMetric | None = None
    # Maps each EPV calculation input to the analyst assumption that supplied it.
    assumption_bindings: dict[str, str] | None = None
    evidence_ids: list[str] = Field(min_length=1)
    assumption_names: list[str] = Field(min_length=1)
    unresolved_comparison_ids: list[str] = Field(default_factory=list)

    @model_validator(mode="after")
    def validate_identity_fields(self) -> "GreenwaldEarningsPowerBridge":
        """Reject whitespace-only metric, period and unit identifiers."""
        for field_name in ("metric_name", "period", "unit"):
            if not getattr(self, field_name).strip():
                raise ValueError(f"{field_name} must not be blank")
        return self

    @model_validator(mode="after")
    def require_unique_lineage(self) -> "GreenwaldEarningsPowerBridge":
        """Prevent duplicate lineage references in the bridge artifact."""
        for field_name in (
            "evidence_ids",
            "assumption_names",
            "unresolved_comparison_ids",
        ):
            values = getattr(self, field_name)
            if any(not value.strip() for value in values):
                raise ValueError(f"{field_name} must not contain blank values")
            if len(values) != len(set(values)):
                raise ValueError(f"{field_name} must be unique")
        if self.assumption_bindings is not None:
            bindings = self.assumption_bindings
            if (
                set(bindings) != _REQUIRED_ASSUMPTIONS
                or len(set(bindings.values())) != len(bindings)
                or any(not name.strip() for name in bindings.values())
            ):
                raise ValueError(
                    "assumption_bindings must map each required EPV input to "
                    "each required EPV input exactly once and a distinct assumption"
                )
            if not set(bindings.values()).issubset(self.assumption_names):
                raise ValueError(
                    "assumption_bindings names must be included in bridge assumption_names"
                )
        if self.normalized_metric is not None:
            metric = self.normalized_metric
            if (
                metric.name != self.metric_name
                or metric.period != self.period
                or metric.unit != self.unit
                or metric.reported_value
                != self.valuation.reported_operating_earnings
            ):
                raise ValueError(
                    "normalized_metric must match the bridge and nested EPV basis"
                )
            if len(metric.adjustments) != len(self.valuation.adjustments):
                raise ValueError(
                    "normalized_metric adjustments must match nested EPV adjustments"
                )
            for source_adjustment, valuation_adjustment in zip(
                metric.adjustments, self.valuation.adjustments, strict=True
            ):
                if (
                    source_adjustment.description
                    != valuation_adjustment.description
                    or source_adjustment.amount != valuation_adjustment.amount
                    or source_adjustment.rationale
                    != valuation_adjustment.rationale
                ):
                    raise ValueError(
                        "normalized_metric adjustments must match nested EPV adjustments"
                    )
            metric_evidence_ids = set(metric.evidence_ids)
            metric_assumption_names: set[str] = set()
            for adjustment in metric.adjustments:
                metric_evidence_ids.update(adjustment.evidence_ids)
                metric_assumption_names.update(adjustment.assumption_names)
            if not metric_evidence_ids.issubset(self.evidence_ids):
                raise ValueError(
                    "normalized_metric evidence IDs must be included in bridge evidence_ids"
                )
            if not metric_assumption_names.issubset(self.assumption_names):
                raise ValueError(
                    "normalized_metric adjustment assumptions must be included "
                    "in bridge assumption_names"
                )
        return self


def build_greenwald_earnings_power_bridge(
    normalization: GreenwaldAccountingNormalization,
    *,
    metric_name: str,
    period: str,
    normalized_tax_rate: Decimal,
    maintenance_capex_after_tax: Decimal,
    capitalization_rate: Decimal,
    net_debt: Decimal,
    diluted_shares: Decimal,
    assumption_bindings: dict[str, str],
) -> GreenwaldEarningsPowerBridge:
    """Build no-growth EPV from one explicitly selected normalized metric.

    The five non-metric inputs must each bind to an attached analyst
    assumption whose numeric value exactly matches the supplied calculation
    input. Tax and capitalization rates use dimensionless units; maintenance
    capex and net debt use the selected metric's monetary unit; diluted shares
    use the corresponding share-count scale (for example, USD millions pairs
    with million shares). No SEC fact selection or unresolved comparison is
    inferred here.
    """
    matches = [
        metric
        for metric in normalization.metrics
        if metric.name == metric_name and metric.period == period
    ]
    if len(matches) != 1:
        raise ValueError(
            "metric_name and period must identify exactly one normalized metric"
        )
    metric = matches[0]

    if set(assumption_bindings) != _REQUIRED_ASSUMPTIONS or len(
        set(assumption_bindings.values())
    ) != len(assumption_bindings):
        raise ValueError(
            "assumption_bindings must map each required EPV input to "
            "each required EPV input exactly once and a distinct assumption"
        )

    assumptions = {item.name: item for item in normalization.assumptions}
    input_values = {
        "normalized_tax_rate": normalized_tax_rate,
        "maintenance_capex_after_tax": maintenance_capex_after_tax,
        "capitalization_rate": capitalization_rate,
        "net_debt": net_debt,
        "diluted_shares": diluted_shares,
    }
    for input_name, assumption_name in assumption_bindings.items():
        assumption = assumptions.get(assumption_name)
        if assumption is None:
            raise ValueError(
                f"assumption {assumption_name!r} is not attached to normalization"
            )
        try:
            recorded_value = Decimal(assumption.value)
        except Exception as exc:
            raise ValueError(
                f"assumption {assumption_name!r} must have a numeric value"
            ) from exc
        if assumption.as_of != normalization.as_of:
            raise ValueError(
                f"assumption {assumption_name!r} must match normalization cutoff"
            )
        if recorded_value != input_values[input_name]:
            raise ValueError(
                f"assumption {assumption_name!r} does not match {input_name}"
            )

        expected_unit = (
            _DIMENSIONLESS_UNITS
            if input_name in {"normalized_tax_rate", "capitalization_rate"}
            else (
                {_share_count_unit(metric.unit)}
                if input_name == "diluted_shares"
                else {metric.unit}
            )
        )
        if (
            assumption.unit is None
            or assumption.unit.strip().casefold()
            not in {unit.casefold() for unit in expected_unit}
        ):
            expected_label = " or ".join(sorted(expected_unit))
            raise ValueError(
                f"assumption {assumption_name!r} for {input_name} must use "
                f"unit {expected_label!r}"
            )

    adjustments = [
        EarningsAdjustment(
            description=item.description,
            amount=item.amount,
            rationale=item.rationale,
        )
        for item in metric.adjustments
    ]
    valuation = EarningsPowerValuation(
        as_of=normalization.as_of,
        source=normalization.source,
        company=normalization.company,
        reported_operating_earnings=metric.reported_value,
        adjustments=adjustments,
        normalized_tax_rate=normalized_tax_rate,
        maintenance_capex_after_tax=maintenance_capex_after_tax,
        capitalization_rate=capitalization_rate,
        net_debt=net_debt,
        diluted_shares=diluted_shares,
    )
    evidence_ids = list(metric.evidence_ids)
    assumption_names = list(assumption_bindings.values())
    for adjustment in metric.adjustments:
        evidence_ids.extend(adjustment.evidence_ids)
        assumption_names.extend(adjustment.assumption_names)

    return GreenwaldEarningsPowerBridge(
        metric_name=metric.name,
        period=metric.period,
        unit=metric.unit,
        valuation=valuation,
        normalized_metric=metric,
        assumption_bindings=dict(assumption_bindings),
        evidence_ids=list(dict.fromkeys(evidence_ids)),
        assumption_names=list(dict.fromkeys(assumption_names)),
        unresolved_comparison_ids=normalization.unresolved_comparison_ids,
    )
