"""Reverse-solve the normalized earnings hurdle implied by a share price."""

from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, ConfigDict, model_validator

from quantmind.knowledge.greenwald_margin_of_safety import (
    GreenwaldMarketPriceObservation,
)
from quantmind.knowledge.greenwald_valuation import GreenwaldEarningsPowerBridge


def _currency_code(unit: str) -> str:
    """Read the leading ISO currency token from a monetary unit label."""
    tokens = unit.split()
    if not tokens:
        raise ValueError("EPV monetary unit must include a currency code")
    return tokens[0].upper()


class GreenwaldReverseValuationResult(BaseModel):
    """Price-implied earnings hurdle under one existing no-growth EPV basis.

    This is not a forecast or an implied CAGR. It solves for the normalized
    operating earnings required to support a price while holding the supplied
    tax, maintenance-capex, capitalization-rate, net-debt and share-count
    assumptions constant.
    """

    model_config = ConfigDict(extra="forbid", frozen=True)

    item_type: Literal["greenwald_reverse_valuation"] = (
        "greenwald_reverse_valuation"
    )
    earnings_power: GreenwaldEarningsPowerBridge
    market_price: GreenwaldMarketPriceObservation
    base_normalized_operating_earnings: Decimal
    implied_equity_value: Decimal
    implied_enterprise_value: Decimal
    implied_sustainable_earnings: Decimal
    implied_normalized_operating_earnings: Decimal
    required_earnings_increase: Decimal
    implied_earnings_multiplier: Decimal

    @model_validator(mode="after")
    def validate_reverse_arithmetic(self) -> "GreenwaldReverseValuationResult":
        """Reconcile the reverse solution to the supplied EPV and price."""
        valuation = self.earnings_power.valuation
        if self.market_price.company.casefold() != valuation.company.casefold():
            raise ValueError("market-price company must match EPV company")
        if self.market_price.as_of < valuation.as_of:
            raise ValueError("market price must not predate the EPV cutoff")
        if self.market_price.currency.upper() != _currency_code(
            self.earnings_power.unit
        ):
            raise ValueError("market-price currency must match EPV currency")
        if valuation.normalized_operating_earnings <= 0:
            raise ValueError(
                "base normalized operating earnings must be positive"
            )
        if valuation.normalized_tax_rate >= 1:
            raise ValueError("normalized tax rate must be below 100%")
        expected_equity = (
            self.market_price.price_per_share * valuation.diluted_shares
        )
        expected_enterprise = expected_equity + valuation.net_debt
        expected_sustainable = (
            expected_enterprise * valuation.capitalization_rate
        )
        expected_operating = (
            expected_sustainable + valuation.maintenance_capex_after_tax
        ) / (Decimal("1") - valuation.normalized_tax_rate)
        expected_increase = (
            expected_operating - valuation.normalized_operating_earnings
        )
        expected_multiplier = (
            expected_operating / valuation.normalized_operating_earnings
        )
        checks = (
            (
                "implied_equity_value",
                self.implied_equity_value,
                expected_equity,
            ),
            (
                "implied_enterprise_value",
                self.implied_enterprise_value,
                expected_enterprise,
            ),
            (
                "implied_sustainable_earnings",
                self.implied_sustainable_earnings,
                expected_sustainable,
            ),
            (
                "implied_normalized_operating_earnings",
                self.implied_normalized_operating_earnings,
                expected_operating,
            ),
            (
                "required_earnings_increase",
                self.required_earnings_increase,
                expected_increase,
            ),
            (
                "implied_earnings_multiplier",
                self.implied_earnings_multiplier,
                expected_multiplier,
            ),
            (
                "base_normalized_operating_earnings",
                self.base_normalized_operating_earnings,
                valuation.normalized_operating_earnings,
            ),
        )
        for field_name, actual, expected in checks:
            if actual != expected:
                raise ValueError(
                    f"{field_name} is inconsistent with reverse valuation inputs"
                )
        return self


def build_greenwald_reverse_valuation(
    earnings_power: GreenwaldEarningsPowerBridge,
    market_price: GreenwaldMarketPriceObservation,
) -> GreenwaldReverseValuationResult:
    """Solve for normalized operating earnings implied by a dated share price.

    The calculation holds the EPV bridge's tax, maintenance-capex,
    capitalization-rate, net-debt and diluted-share assumptions constant.
    A later market-price observation is permitted and remains separately
    dated. No growth rate, forecast horizon, or probability is inferred.
    """
    valuation = earnings_power.valuation
    if market_price.company.casefold() != valuation.company.casefold():
        raise ValueError("market-price company must match EPV company")
    if market_price.as_of < valuation.as_of:
        raise ValueError("market price must not predate the EPV cutoff")
    if market_price.currency.upper() != _currency_code(earnings_power.unit):
        raise ValueError("market-price currency must match EPV currency")
    if valuation.normalized_operating_earnings <= 0:
        raise ValueError("base normalized operating earnings must be positive")
    if valuation.normalized_tax_rate >= 1:
        raise ValueError("normalized tax rate must be below 100%")

    implied_equity = market_price.price_per_share * valuation.diluted_shares
    implied_enterprise = implied_equity + valuation.net_debt
    implied_sustainable = implied_enterprise * valuation.capitalization_rate
    implied_operating = (
        implied_sustainable + valuation.maintenance_capex_after_tax
    ) / (Decimal("1") - valuation.normalized_tax_rate)
    base_operating = valuation.normalized_operating_earnings
    return GreenwaldReverseValuationResult(
        earnings_power=earnings_power,
        market_price=market_price,
        base_normalized_operating_earnings=base_operating,
        implied_equity_value=implied_equity,
        implied_enterprise_value=implied_enterprise,
        implied_sustainable_earnings=implied_sustainable,
        implied_normalized_operating_earnings=implied_operating,
        required_earnings_increase=implied_operating - base_operating,
        implied_earnings_multiplier=implied_operating / base_operating,
    )
