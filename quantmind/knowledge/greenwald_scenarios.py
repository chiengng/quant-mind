"""Explicit Greenwald valuation scenarios with assumption lineage."""

from datetime import datetime
from decimal import Decimal, InvalidOperation
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from quantmind.knowledge.greenwald import (
    GreenwaldAnalystAssumption,
    _share_count_unit,
)
from quantmind.knowledge.greenwald_asset_valuation import (
    GreenwaldAssetValueBridge,
)
from quantmind.knowledge.greenwald_valuation import GreenwaldEarningsPowerBridge

_DIMENSIONLESS_UNITS = {"1", "ratio", "dimensionless"}


class GreenwaldValuationScenario(BaseModel):
    """One fully specified stress case; inputs are analyst assumptions."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    name: str = Field(min_length=1)
    rationale: str = Field(min_length=1)
    unit: str = Field(min_length=1)
    normalized_earnings_multiplier: Decimal = Field(gt=0)
    normalized_tax_rate: Decimal = Field(ge=0, le=1)
    maintenance_capex_after_tax: Decimal = Field(ge=0)
    capitalization_rate: Decimal = Field(gt=0, le=1)
    net_debt: Decimal
    reproduction_nav_adjustment: Decimal
    assumption_bindings: dict[str, GreenwaldAnalystAssumption] = Field(
        min_length=6, max_length=6
    )

    @model_validator(mode="after")
    def validate_assumption_bindings(self) -> "GreenwaldValuationScenario":
        """Bind each numeric scenario input to a sourced analyst assumption."""
        if not self.name.strip():
            raise ValueError("scenario name must not be blank")
        if not self.rationale.strip():
            raise ValueError("scenario rationale must not be blank")
        expected_fields = {
            "normalized_earnings_multiplier",
            "normalized_tax_rate",
            "maintenance_capex_after_tax",
            "capitalization_rate",
            "net_debt",
            "reproduction_nav_adjustment",
        }
        if set(self.assumption_bindings) != expected_fields:
            raise ValueError(
                "assumption_bindings must cover each scenario input exactly once"
            )
        if not self.unit.strip():
            raise ValueError("scenario monetary unit must not be blank")
        dimensionless_fields = {
            "normalized_earnings_multiplier",
            "normalized_tax_rate",
            "capitalization_rate",
        }
        for field_name, assumption in self.assumption_bindings.items():
            if not assumption.name.strip():
                raise ValueError(
                    f"assumption for {field_name} must have a nonblank name"
                )
            expected_units = (
                _DIMENSIONLESS_UNITS
                if field_name in dimensionless_fields
                else {self.unit.strip().casefold()}
            )
            actual_unit = (assumption.unit or "").strip().casefold()
            if actual_unit not in expected_units:
                expected_label = " or ".join(sorted(expected_units))
                raise ValueError(
                    f"assumption for {field_name} must use unit {expected_label!r}"
                )
            try:
                assumption_value = Decimal(assumption.value)
            except InvalidOperation as exc:
                raise ValueError(
                    f"assumption for {field_name} must have a numeric value"
                ) from exc
            if assumption_value != getattr(self, field_name):
                raise ValueError(
                    f"assumption value for {field_name} must match scenario input"
                )
        return self


class GreenwaldValuationScenarioResult(BaseModel):
    """Calculated scenario outputs and the source/assumption lineage."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    item_type: Literal["greenwald_valuation_scenario_result"] = (
        "greenwald_valuation_scenario_result"
    )
    company: str = Field(min_length=1)
    scenario_name: str = Field(min_length=1)
    as_of: datetime
    period: str = Field(min_length=1)
    unit: str = Field(min_length=1)
    diluted_shares_unit: str = Field(min_length=1)
    diluted_shares: Decimal = Field(gt=0)
    preferred_claims: Decimal = Field(ge=0)
    base_normalized_operating_earnings: Decimal
    normalized_operating_earnings: Decimal
    sustainable_earnings: Decimal
    earnings_power_enterprise_value: Decimal
    earnings_power_equity_value: Decimal
    earnings_power_value_per_share: Decimal
    reproduction_net_asset_value: Decimal
    reproduction_value_per_share: Decimal
    franchise_value: Decimal
    franchise_value_per_share: Decimal
    evidence_ids: list[str] = Field(min_length=1)
    assumption_names: list[str] = Field(min_length=6)
    assumption_bindings: dict[str, GreenwaldAnalystAssumption] = Field(
        min_length=6, max_length=6
    )

    @model_validator(mode="after")
    def validate_lineage(self) -> "GreenwaldValuationScenarioResult":
        """Keep all scenario lineage references unique."""
        for field_name in ("company", "scenario_name", "period", "unit"):
            if not getattr(self, field_name).strip():
                raise ValueError(f"{field_name} must not be blank")
        for field_name in ("evidence_ids", "assumption_names"):
            values = getattr(self, field_name)
            if any(not value.strip() for value in values):
                raise ValueError(f"{field_name} must not contain blank values")
            if len(values) != len(set(values)):
                raise ValueError(f"{field_name} must be unique")
        if set(self.assumption_bindings) != {
            "normalized_earnings_multiplier",
            "normalized_tax_rate",
            "maintenance_capex_after_tax",
            "capitalization_rate",
            "net_debt",
            "reproduction_nav_adjustment",
        }:
            raise ValueError(
                "assumption_bindings must cover all scenario inputs"
            )
        if self.assumption_names != [
            assumption.name for assumption in self.assumption_bindings.values()
        ]:
            raise ValueError("assumption_names must match bound assumptions")
        if self.diluted_shares_unit.strip().casefold() != _share_count_unit(
            self.unit
        ):
            raise ValueError(
                "diluted_shares_unit must match the scale implied by result unit"
            )
        if not self.unit.strip():
            raise ValueError("result monetary unit must not be blank")
        expected_values: dict[str, Decimal] = {}
        expected_fields = (
            "normalized_earnings_multiplier",
            "normalized_tax_rate",
            "maintenance_capex_after_tax",
            "capitalization_rate",
            "net_debt",
            "reproduction_nav_adjustment",
        )
        for field_name in expected_fields:
            assumption = self.assumption_bindings[field_name]
            expected_units = (
                _DIMENSIONLESS_UNITS
                if field_name
                in {
                    "normalized_earnings_multiplier",
                    "normalized_tax_rate",
                    "capitalization_rate",
                }
                else {self.unit.strip().casefold()}
            )
            if (assumption.unit or "").strip().casefold() not in expected_units:
                expected_label = " or ".join(sorted(expected_units))
                raise ValueError(
                    f"assumption for {field_name} must use unit {expected_label!r}"
                )
            if assumption.as_of != self.as_of:
                raise ValueError(
                    f"assumption for {field_name} must match result cutoff"
                )
            try:
                recorded = Decimal(assumption.value)
            except InvalidOperation as exc:
                raise ValueError(
                    f"assumption for {field_name} must be numeric"
                ) from exc
            expected_values[field_name] = recorded
        expected_normalized_earnings = (
            self.base_normalized_operating_earnings
            * expected_values["normalized_earnings_multiplier"]
        )
        if self.normalized_operating_earnings != expected_normalized_earnings:
            raise ValueError(
                "normalized_operating_earnings is inconsistent with multiplier"
            )
        tax_rate = expected_values["normalized_tax_rate"]
        maintenance = expected_values["maintenance_capex_after_tax"]
        cap_rate = expected_values["capitalization_rate"]
        net_debt = expected_values["net_debt"]
        expected_sustainable = (
            self.normalized_operating_earnings * (Decimal("1") - tax_rate)
            - maintenance
        )
        if self.sustainable_earnings != expected_sustainable:
            raise ValueError("sustainable_earnings is inconsistent with inputs")
        expected_enterprise = expected_sustainable / cap_rate
        if self.earnings_power_enterprise_value != expected_enterprise:
            raise ValueError("earnings_power_enterprise_value is inconsistent")
        expected_equity = expected_enterprise - net_debt - self.preferred_claims
        if self.earnings_power_equity_value != expected_equity:
            raise ValueError("earnings_power_equity_value is inconsistent")
        if (
            self.earnings_power_value_per_share
            != expected_equity / self.diluted_shares
        ):
            raise ValueError("earnings_power_value_per_share is inconsistent")
        if self.reproduction_value_per_share != (
            self.reproduction_net_asset_value / self.diluted_shares
        ):
            raise ValueError("reproduction_value_per_share is inconsistent")
        expected_franchise = expected_equity - self.reproduction_net_asset_value
        if self.franchise_value != expected_franchise:
            raise ValueError("franchise_value is inconsistent")
        if self.franchise_value_per_share != (
            expected_franchise / self.diluted_shares
        ):
            raise ValueError("franchise_value_per_share is inconsistent")
        return self


def build_greenwald_valuation_scenarios(
    asset_value: GreenwaldAssetValueBridge,
    earnings_power: GreenwaldEarningsPowerBridge,
    scenarios: list[GreenwaldValuationScenario],
) -> list[GreenwaldValuationScenarioResult]:
    """Evaluate explicit scenarios against one aligned asset/EPV baseline.

    Scenarios replace the baseline EPV tax, maintenance-capex, capitalization
    rate and net-debt assumptions, scale normalized operating earnings, and
    apply an explicit adjustment to reproduction NAV. No scenario is assigned
    a probability and no missing input is inferred.
    """
    if not scenarios:
        raise ValueError("at least one valuation scenario is required")
    asset = asset_value.valuation
    epv = earnings_power.valuation
    if asset.valuation_basis != "reproduction":
        raise ValueError("scenarios require a reproduction asset basis")
    if asset.business_viability != "viable":
        raise ValueError("scenarios require a viable business")
    if asset.company != epv.company:
        raise ValueError("asset value and EPV company names must match")
    if asset.as_of != epv.as_of:
        raise ValueError("asset value and EPV information cutoffs must match")
    if (
        asset_value.period.strip().casefold()
        != earnings_power.period.strip().casefold()
    ):
        raise ValueError("asset value and EPV reporting periods must match")
    if (
        asset_value.unit.strip().casefold()
        != earnings_power.unit.strip().casefold()
    ):
        raise ValueError("asset value and EPV units must match")
    if asset_value.diluted_shares_unit.strip().casefold() != _share_count_unit(
        asset_value.unit
    ):
        raise ValueError(
            "asset diluted share unit must match monetary unit scale"
        )
    if asset.diluted_shares != epv.diluted_shares:
        raise ValueError("asset value and EPV diluted shares must match")
    names = [item.name for item in scenarios]
    if len(names) != len(set(names)):
        raise ValueError("scenario names must be unique")

    evidence_ids = list(
        dict.fromkeys(asset_value.evidence_ids + earnings_power.evidence_ids)
    )
    results: list[GreenwaldValuationScenarioResult] = []
    for scenario in scenarios:
        if (
            scenario.unit.strip().casefold()
            != asset_value.unit.strip().casefold()
        ):
            raise ValueError(
                "scenario unit must match asset value and EPV units"
            )
        if any(
            assumption.as_of != asset.as_of
            for assumption in scenario.assumption_bindings.values()
        ):
            raise ValueError(
                "scenario assumptions must match the valuation information cutoff"
            )
        normalized_earnings = (
            epv.normalized_operating_earnings
            * scenario.normalized_earnings_multiplier
        )
        sustainable_earnings = (
            normalized_earnings * (Decimal("1") - scenario.normalized_tax_rate)
            - scenario.maintenance_capex_after_tax
        )
        enterprise_value = sustainable_earnings / scenario.capitalization_rate
        equity_value = (
            enterprise_value - scenario.net_debt - asset.preferred_claims
        )
        nav = asset.net_asset_value + scenario.reproduction_nav_adjustment
        epv_per_share = equity_value / asset.diluted_shares
        nav_per_share = nav / asset.diluted_shares
        franchise_value = equity_value - nav
        results.append(
            GreenwaldValuationScenarioResult(
                company=asset.company,
                scenario_name=scenario.name,
                as_of=asset.as_of,
                period=earnings_power.period,
                unit=asset_value.unit,
                diluted_shares_unit=asset_value.diluted_shares_unit,
                diluted_shares=asset.diluted_shares,
                preferred_claims=asset.preferred_claims,
                base_normalized_operating_earnings=epv.normalized_operating_earnings,
                normalized_operating_earnings=normalized_earnings,
                sustainable_earnings=sustainable_earnings,
                earnings_power_enterprise_value=enterprise_value,
                earnings_power_equity_value=equity_value,
                earnings_power_value_per_share=epv_per_share,
                reproduction_net_asset_value=nav,
                reproduction_value_per_share=nav_per_share,
                franchise_value=franchise_value,
                franchise_value_per_share=franchise_value
                / asset.diluted_shares,
                evidence_ids=evidence_ids,
                assumption_names=[
                    assumption.name
                    for assumption in scenario.assumption_bindings.values()
                ],
                assumption_bindings=scenario.assumption_bindings,
            )
        )
    return results
