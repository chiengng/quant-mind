"""Compare reproduction value with normalized earnings power."""

from datetime import datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from quantmind.knowledge.greenwald import _share_count_unit
from quantmind.knowledge.greenwald_asset_valuation import (
    GreenwaldAssetValueBridge,
)
from quantmind.knowledge.greenwald_valuation import (
    GreenwaldEarningsPowerBridge,
)


class GreenwaldFranchiseValueAnalysis(BaseModel):
    """Traceable comparison of reproduction NAV and no-growth EPV."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    item_type: Literal["greenwald_franchise_value_analysis"] = (
        "greenwald_franchise_value_analysis"
    )
    company: str = Field(min_length=1)
    as_of: datetime
    period: str = Field(min_length=1)
    unit: str = Field(min_length=1)
    diluted_shares_unit: str = Field(min_length=1)
    diluted_shares: Decimal = Field(gt=0)
    preferred_claims: Decimal = Field(ge=0)
    reproduction_net_asset_value: Decimal
    reproduction_value_per_share: Decimal
    earnings_power_equity_value: Decimal
    earnings_power_value_per_share: Decimal
    franchise_value: Decimal
    franchise_value_per_share: Decimal
    evidence_ids: list[str] = Field(min_length=1)
    assumption_names: list[str] = Field(default_factory=list)
    unresolved_comparison_ids: list[str] = Field(default_factory=list)

    @model_validator(mode="after")
    def validate_value_relationships(self) -> "GreenwaldFranchiseValueAnalysis":
        """Keep total and per-share franchise values arithmetically aligned."""
        for field_name in ("company", "period", "unit"):
            if not getattr(self, field_name).strip():
                raise ValueError(
                    f"franchise valuation {field_name} must not be blank"
                )
        if self.diluted_shares_unit.strip().casefold() != _share_count_unit(
            self.unit
        ):
            raise ValueError(
                "diluted_shares_unit must match the scale implied by franchise unit"
            )
        if self.franchise_value != (
            self.earnings_power_equity_value - self.reproduction_net_asset_value
        ):
            raise ValueError(
                "franchise_value must equal EPV equity value less NAV"
            )
        if self.reproduction_value_per_share != (
            self.reproduction_net_asset_value / self.diluted_shares
        ):
            raise ValueError(
                "reproduction value per share must equal NAV per share"
            )
        if self.earnings_power_value_per_share != (
            self.earnings_power_equity_value / self.diluted_shares
        ):
            raise ValueError(
                "EPV per share must equal EPV equity value per share"
            )
        if self.franchise_value_per_share != (
            self.earnings_power_value_per_share
            - self.reproduction_value_per_share
        ):
            raise ValueError(
                "franchise value per share must equal EPV per share less "
                "reproduction value per share"
            )
        return self

    @model_validator(mode="after")
    def require_unique_lineage(self) -> "GreenwaldFranchiseValueAnalysis":
        """Reject duplicated evidence, assumptions and unresolved comparisons."""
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
        return self


def build_greenwald_franchise_value_analysis(
    asset_value: GreenwaldAssetValueBridge,
    earnings_power: GreenwaldEarningsPowerBridge,
) -> GreenwaldFranchiseValueAnalysis:
    """Calculate franchise value as EPV less reproduction net asset value.

    The comparison is only valid when both inputs refer to the same company,
    information cutoff, currency unit and diluted-share basis. Asset inputs
    must use reproduction value for a viable business. The function does not
    infer a moat or assert that positive franchise value is durable.
    """
    asset = asset_value.valuation
    epv = earnings_power.valuation

    if asset.valuation_basis != "reproduction":
        raise ValueError("franchise value requires a reproduction asset basis")
    if asset.business_viability != "viable":
        raise ValueError("franchise value requires a viable business")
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
    expected_shares_unit = _share_count_unit(asset_value.unit)
    if asset.diluted_shares_unit.strip().casefold() != expected_shares_unit:
        raise ValueError(
            "asset diluted share unit must match monetary unit scale"
        )
    if asset.diluted_shares != epv.diluted_shares:
        raise ValueError("asset value and EPV diluted shares must match")

    reproduction_nav = asset.net_asset_value
    reproduction_per_share = asset.value_per_share
    epv_equity_value = epv.equity_value - asset.preferred_claims
    epv_per_share = epv_equity_value / asset.diluted_shares
    franchise_value = epv_equity_value - reproduction_nav
    franchise_per_share = epv_per_share - reproduction_per_share

    return GreenwaldFranchiseValueAnalysis(
        company=asset.company,
        as_of=asset.as_of,
        period=earnings_power.period,
        unit=asset_value.unit,
        diluted_shares_unit=asset.diluted_shares_unit,
        diluted_shares=asset.diluted_shares,
        preferred_claims=asset.preferred_claims,
        reproduction_net_asset_value=reproduction_nav,
        reproduction_value_per_share=reproduction_per_share,
        earnings_power_equity_value=epv_equity_value,
        earnings_power_value_per_share=epv_per_share,
        franchise_value=franchise_value,
        franchise_value_per_share=franchise_per_share,
        evidence_ids=list(
            dict.fromkeys(
                asset_value.evidence_ids + earnings_power.evidence_ids
            )
        ),
        assumption_names=list(
            dict.fromkeys(
                asset_value.assumption_names + earnings_power.assumption_names
            )
        ),
        unresolved_comparison_ids=list(
            dict.fromkeys(
                asset_value.unresolved_comparison_ids
                + earnings_power.unresolved_comparison_ids
            )
        ),
    )
