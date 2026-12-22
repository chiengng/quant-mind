"""Greenwald asset-value and earnings-power valuation contracts.

These are transparent calculation inputs, not automated appraisals. Every
adjusted asset value and every earnings adjustment must be supplied explicitly.
"""

from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from quantmind.knowledge._flatten import FlattenKnowledge


class AssetValueLine(BaseModel):
    """One reported asset and its explicitly assumed value for the chosen basis."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    name: str = Field(min_length=1)
    reported_value: Decimal = Field(ge=0)
    adjusted_value: Decimal = Field(ge=0)
    adjustment_rationale: str | None = None

    @model_validator(mode="after")
    def require_rationale_for_adjustment(self) -> "AssetValueLine":
        """Require an explanation whenever reported value is changed."""
        if self.adjusted_value != self.reported_value and not (
            self.adjustment_rationale and self.adjustment_rationale.strip()
        ):
            raise ValueError(
                "adjustment_rationale is required when values differ"
            )
        return self


class AssetValuation(FlattenKnowledge):
    """Asset-based valuation using explicit liquidation or reproduction values."""

    item_type: Literal["asset_valuation"] = "asset_valuation"

    company: str = Field(min_length=1)
    valuation_basis: Literal["liquidation", "reproduction"]
    business_viability: Literal["viable", "non_viable", "uncertain"]
    assets: list[AssetValueLine] = Field(min_length=1)
    total_liabilities: Decimal = Field(ge=0)
    preferred_claims: Decimal = Field(default=Decimal("0"), ge=0)
    diluted_shares: Decimal = Field(gt=0)

    @property
    def adjusted_asset_value(self) -> Decimal:
        """Sum explicitly supplied adjusted asset values."""
        return sum(
            (asset.adjusted_value for asset in self.assets), Decimal("0")
        )

    @property
    def net_asset_value(self) -> Decimal:
        """Adjusted assets less liabilities and preferred claims."""
        return (
            self.adjusted_asset_value
            - self.total_liabilities
            - self.preferred_claims
        )

    @property
    def value_per_share(self) -> Decimal:
        """Net asset value divided by diluted shares."""
        return self.net_asset_value / self.diluted_shares


class EarningsAdjustment(BaseModel):
    """One signed adjustment from reported to sustainable operating earnings."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    description: str = Field(min_length=1)
    amount: Decimal
    rationale: str = Field(min_length=1)


class EarningsPowerValuation(FlattenKnowledge):
    """No-growth earnings-power valuation with explicit normalization inputs.

    Maintenance capex is deducted after tax to keep the tax treatment explicit
    and avoid silently assuming a tax shield.
    """

    item_type: Literal["earnings_power_valuation"] = "earnings_power_valuation"

    company: str = Field(min_length=1)
    reported_operating_earnings: Decimal
    adjustments: list[EarningsAdjustment] = Field(default_factory=list)
    normalized_tax_rate: Decimal = Field(ge=0, le=1)
    maintenance_capex_after_tax: Decimal = Field(ge=0)
    capitalization_rate: Decimal = Field(gt=0, le=1)
    net_debt: Decimal
    diluted_shares: Decimal = Field(gt=0)

    @property
    def normalized_operating_earnings(self) -> Decimal:
        """Reported operating earnings plus signed normalization adjustments."""
        return self.reported_operating_earnings + sum(
            (adjustment.amount for adjustment in self.adjustments), Decimal("0")
        )

    @property
    def normalized_after_tax_earnings(self) -> Decimal:
        """Normalized operating earnings after the explicit tax rate."""
        return self.normalized_operating_earnings * (
            Decimal("1") - self.normalized_tax_rate
        )

    @property
    def sustainable_earnings(self) -> Decimal:
        """After-tax earnings less explicitly estimated maintenance capex."""
        return (
            self.normalized_after_tax_earnings
            - self.maintenance_capex_after_tax
        )

    @property
    def enterprise_value(self) -> Decimal:
        """No-growth earnings power capitalized at the supplied rate."""
        return self.sustainable_earnings / self.capitalization_rate

    @property
    def equity_value(self) -> Decimal:
        """Enterprise value less net debt; negative net debt is net cash."""
        return self.enterprise_value - self.net_debt

    @property
    def value_per_share(self) -> Decimal:
        """Equity value divided by diluted shares."""
        return self.equity_value / self.diluted_shares
