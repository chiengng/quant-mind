"""Explicit-assumption growth/fade valuation built from a Greenwald EPV bridge.

This module automates deterministic discounting only. It never estimates growth,
chooses a terminal rate, or treats a projection as reported SEC evidence.
"""

from datetime import datetime
from decimal import Decimal, InvalidOperation
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from quantmind.knowledge._base import SourceRef
from quantmind.knowledge.greenwald import GreenwaldAnalystAssumption
from quantmind.knowledge.greenwald_valuation import GreenwaldEarningsPowerBridge

_DIMENSIONLESS_UNITS = {"1", "ratio", "dimensionless"}
_ZERO = Decimal("0")
_ONE = Decimal("1")


def _assumption_decimal(assumption: GreenwaldAnalystAssumption) -> Decimal:
    """Parse one analyst assumption without accepting non-numeric text."""
    try:
        value = Decimal(assumption.value)
    except InvalidOperation as exc:
        raise ValueError(
            f"assumption {assumption.name!r} must have a numeric value"
        ) from exc
    if not value.is_finite():
        raise ValueError(
            f"assumption {assumption.name!r} must be a finite numeric value"
        )
    return value


def _present_value(amount: Decimal, rate: Decimal, year: int) -> Decimal:
    """Discount one year-end amount at an explicit annual rate."""
    return amount / ((_ONE + rate) ** year)


class GreenwaldGrowthFadeValuation(BaseModel):
    """Discount an explicit growth path into a terminal-growth value."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    item_type: Literal["greenwald_growth_fade_valuation"] = (
        "greenwald_growth_fade_valuation"
    )
    as_of: datetime
    source: SourceRef
    earnings_power_bridge: GreenwaldEarningsPowerBridge
    annual_growth_assumptions: list[GreenwaldAnalystAssumption] = Field(
        min_length=1
    )
    terminal_growth_assumption: GreenwaldAnalystAssumption
    discount_rate_assumption: GreenwaldAnalystAssumption
    preferred_claims_assumption: GreenwaldAnalystAssumption
    projected_sustainable_earnings: list[Decimal] = Field(min_length=1)
    discounted_annual_earnings: list[Decimal] = Field(min_length=1)
    terminal_value: Decimal
    discounted_terminal_value: Decimal
    enterprise_value: Decimal
    equity_value: Decimal
    value_per_share: Decimal

    @model_validator(mode="after")
    def validate_projection_and_lineage(self) -> "GreenwaldGrowthFadeValuation":
        """Recompute every projection and enforce complete assumption lineage."""
        bridge = self.earnings_power_bridge
        valuation = bridge.valuation
        assumptions = [
            *self.annual_growth_assumptions,
            self.terminal_growth_assumption,
            self.discount_rate_assumption,
            self.preferred_claims_assumption,
        ]
        names = [item.name for item in assumptions]
        if len(names) != len(set(names)):
            raise ValueError("growth/fade assumption names must be unique")
        if self.as_of != valuation.as_of or self.source != valuation.source:
            raise ValueError(
                "growth/fade cutoff and source must match the EPV bridge"
            )
        if len(self.projected_sustainable_earnings) != len(
            self.annual_growth_assumptions
        ) or len(self.discounted_annual_earnings) != len(
            self.annual_growth_assumptions
        ):
            raise ValueError("each growth year must have one projection and PV")

        growth_rates: list[Decimal] = []
        for assumption in self.annual_growth_assumptions:
            if (
                assumption.unit or ""
            ).strip().casefold() not in _DIMENSIONLESS_UNITS:
                raise ValueError(
                    "annual growth assumptions must be dimensionless"
                )
            if assumption.as_of != valuation.as_of:
                raise ValueError(
                    "all growth assumptions must match the EPV cutoff"
                )
            rate = _assumption_decimal(assumption)
            if rate <= -_ONE:
                raise ValueError("annual growth rates must be greater than -1")
            growth_rates.append(rate)

        for assumption in (
            self.terminal_growth_assumption,
            self.discount_rate_assumption,
        ):
            if (
                assumption.unit or ""
            ).strip().casefold() not in _DIMENSIONLESS_UNITS:
                raise ValueError(
                    "terminal growth and discount rates must be dimensionless"
                )
            if assumption.as_of != valuation.as_of:
                raise ValueError(
                    "all growth/fade assumptions must match the EPV cutoff"
                )

        if (self.preferred_claims_assumption.unit or "").strip().casefold() != (
            bridge.unit.strip().casefold()
        ):
            raise ValueError(
                "preferred claims must use the EPV bridge monetary unit"
            )
        if self.preferred_claims_assumption.as_of != valuation.as_of:
            raise ValueError("preferred claims must match the EPV cutoff")

        terminal_growth = _assumption_decimal(self.terminal_growth_assumption)
        discount_rate = _assumption_decimal(self.discount_rate_assumption)
        preferred_claims = _assumption_decimal(self.preferred_claims_assumption)
        if terminal_growth <= -_ONE:
            raise ValueError("terminal growth rate must be greater than -1")
        if discount_rate <= terminal_growth:
            raise ValueError("discount rate must exceed terminal growth rate")
        if discount_rate <= _ZERO:
            raise ValueError("discount rate must be positive")
        if preferred_claims < _ZERO:
            raise ValueError("preferred claims must not be negative")

        projected: list[Decimal] = []
        discounted: list[Decimal] = []
        prior = valuation.sustainable_earnings
        for year, rate in enumerate(growth_rates, start=1):
            prior = prior * (_ONE + rate)
            projected.append(prior)
            discounted.append(_present_value(prior, discount_rate, year))

        expected_terminal = (
            projected[-1]
            * (_ONE + terminal_growth)
            / (discount_rate - terminal_growth)
        )
        discounted_terminal = _present_value(
            expected_terminal, discount_rate, len(projected)
        )
        enterprise_value = sum(discounted, _ZERO) + discounted_terminal
        equity_value = enterprise_value - valuation.net_debt - preferred_claims
        value_per_share = equity_value / valuation.diluted_shares

        expected = (
            (
                "projected_sustainable_earnings",
                self.projected_sustainable_earnings,
                projected,
            ),
            (
                "discounted_annual_earnings",
                self.discounted_annual_earnings,
                discounted,
            ),
            ("terminal_value", self.terminal_value, expected_terminal),
            (
                "discounted_terminal_value",
                self.discounted_terminal_value,
                discounted_terminal,
            ),
            ("enterprise_value", self.enterprise_value, enterprise_value),
            ("equity_value", self.equity_value, equity_value),
            ("value_per_share", self.value_per_share, value_per_share),
        )
        for field_name, actual, calculated in expected:
            if actual != calculated:
                raise ValueError(
                    f"{field_name} does not match the supplied assumptions"
                )
        return self


def build_greenwald_growth_fade_valuation(
    earnings_power_bridge: GreenwaldEarningsPowerBridge,
    *,
    annual_growth_assumptions: list[GreenwaldAnalystAssumption],
    terminal_growth_assumption: GreenwaldAnalystAssumption,
    discount_rate_assumption: GreenwaldAnalystAssumption,
    preferred_claims_assumption: GreenwaldAnalystAssumption,
) -> GreenwaldGrowthFadeValuation:
    """Build a growth/fade value from explicitly sourced analyst assumptions.

    The starting sustainable earnings, net debt and diluted shares are taken
    from one existing EPV bridge. Every forecast growth rate, terminal growth
    rate, discount rate and preferred claim is supplied as a named assumption
    dated to the same valuation cutoff. Annual cash flows are discounted at
    year-end; terminal value uses a Gordon-growth perpetuity after the final
    explicit forecast year. No growth rate or claim is inferred from SEC facts.
    """
    bridge = earnings_power_bridge
    valuation = bridge.valuation
    if not annual_growth_assumptions:
        raise ValueError("at least one annual growth assumption is required")
    growth_rates = [
        _assumption_decimal(item) for item in annual_growth_assumptions
    ]
    terminal_growth = _assumption_decimal(terminal_growth_assumption)
    discount_rate = _assumption_decimal(discount_rate_assumption)
    preferred_claims = _assumption_decimal(preferred_claims_assumption)
    if (
        terminal_growth <= -_ONE
        or discount_rate <= terminal_growth
        or discount_rate <= _ZERO
    ):
        raise ValueError(
            "discount rate must be positive and exceed terminal growth"
        )
    if preferred_claims < _ZERO:
        raise ValueError("preferred claims must not be negative")

    projected: list[Decimal] = []
    discounted: list[Decimal] = []
    prior = valuation.sustainable_earnings
    for year, rate in enumerate(growth_rates, start=1):
        if rate <= -_ONE:
            raise ValueError("annual growth rates must be greater than -1")
        prior *= _ONE + rate
        projected.append(prior)
        discounted.append(_present_value(prior, discount_rate, year))
    terminal_value = (
        projected[-1]
        * (_ONE + terminal_growth)
        / (discount_rate - terminal_growth)
    )
    discounted_terminal = _present_value(
        terminal_value, discount_rate, len(projected)
    )
    enterprise_value = sum(discounted, _ZERO) + discounted_terminal
    equity_value = enterprise_value - valuation.net_debt - preferred_claims
    value_per_share = equity_value / valuation.diluted_shares

    return GreenwaldGrowthFadeValuation(
        as_of=valuation.as_of,
        source=valuation.source,
        earnings_power_bridge=bridge,
        annual_growth_assumptions=annual_growth_assumptions,
        terminal_growth_assumption=terminal_growth_assumption,
        discount_rate_assumption=discount_rate_assumption,
        preferred_claims_assumption=preferred_claims_assumption,
        projected_sustainable_earnings=projected,
        discounted_annual_earnings=discounted,
        terminal_value=terminal_value,
        discounted_terminal_value=discounted_terminal,
        enterprise_value=enterprise_value,
        equity_value=equity_value,
        value_per_share=value_per_share,
    )


__all__ = [
    "GreenwaldGrowthFadeValuation",
    "build_greenwald_growth_fade_valuation",
]
