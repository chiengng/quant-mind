"""Explicit-assumption Greenwald value-creation factor calculations."""

from datetime import datetime
from decimal import Decimal, InvalidOperation
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from quantmind.knowledge.greenwald import GreenwaldAnalystAssumption

_DIMENSIONLESS_UNITS = {"1", "ratio", "dimensionless"}
_ZERO = Decimal("0")
_ONE = Decimal("1")


def _numeric_assumption(
    assumption: GreenwaldAnalystAssumption,
) -> Decimal:
    """Parse one finite Decimal assumption."""
    try:
        value = Decimal(assumption.value)
    except InvalidOperation as exc:
        raise ValueError(
            f"assumption {assumption.name!r} must be numeric"
        ) from exc
    if not value.is_finite():
        raise ValueError(
            f"assumption {assumption.name!r} must be finite"
        )
    return value


class GreenwaldValueCreationAnalysis(BaseModel):
    """ROIC spread, economic profit and implied growth from explicit inputs."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    item_type: Literal["greenwald_value_creation_analysis"] = (
        "greenwald_value_creation_analysis"
    )
    as_of: datetime
    unit: str = Field(min_length=1)
    nopat_assumption: GreenwaldAnalystAssumption
    invested_capital_assumption: GreenwaldAnalystAssumption
    wacc_assumption: GreenwaldAnalystAssumption
    reinvestment_rate_assumption: GreenwaldAnalystAssumption
    return_on_invested_capital: Decimal
    value_creation_spread: Decimal
    economic_profit: Decimal
    implied_growth_rate: Decimal

    @model_validator(mode="after")
    def validate_calculations_and_assumptions(
        self,
    ) -> "GreenwaldValueCreationAnalysis":
        """Enforce unit/cutoff alignment and recompute all outputs."""
        assumptions = (
            self.nopat_assumption,
            self.invested_capital_assumption,
            self.wacc_assumption,
            self.reinvestment_rate_assumption,
        )
        if len({item.name for item in assumptions}) != len(assumptions):
            raise ValueError("value-creation assumption names must be unique")
        if not self.unit.strip():
            raise ValueError("monetary unit must not be blank")
        for assumption in assumptions:
            if assumption.as_of != self.as_of:
                raise ValueError(
                    "all value-creation assumptions must share one cutoff"
                )
        for assumption in (
            self.nopat_assumption,
            self.invested_capital_assumption,
        ):
            if (assumption.unit or "").strip().casefold() != (
                self.unit.strip().casefold()
            ):
                raise ValueError(
                    "NOPAT and invested capital must use the same monetary unit"
                )
        for assumption in (
            self.wacc_assumption,
            self.reinvestment_rate_assumption,
        ):
            if (assumption.unit or "").strip().casefold() not in _DIMENSIONLESS_UNITS:
                raise ValueError(
                    "WACC and reinvestment rate must be dimensionless"
                )

        nopat = _numeric_assumption(self.nopat_assumption)
        invested_capital = _numeric_assumption(
            self.invested_capital_assumption
        )
        wacc = _numeric_assumption(self.wacc_assumption)
        reinvestment_rate = _numeric_assumption(
            self.reinvestment_rate_assumption
        )
        if invested_capital <= _ZERO:
            raise ValueError("invested capital must be positive")
        if wacc < _ZERO or wacc > _ONE:
            raise ValueError("WACC must be between zero and one")
        if reinvestment_rate < _ZERO or reinvestment_rate > _ONE:
            raise ValueError("reinvestment rate must be between zero and one")

        roic = nopat / invested_capital
        spread = roic - wacc
        economic_profit = spread * invested_capital
        implied_growth = roic * reinvestment_rate
        expected = (
            ("return_on_invested_capital", self.return_on_invested_capital, roic),
            ("value_creation_spread", self.value_creation_spread, spread),
            ("economic_profit", self.economic_profit, economic_profit),
            ("implied_growth_rate", self.implied_growth_rate, implied_growth),
        )
        for field_name, actual, calculated in expected:
            if actual != calculated:
                raise ValueError(
                    f"{field_name} does not match the supplied assumptions"
                )
        return self


def build_greenwald_value_creation_analysis(
    *,
    as_of: datetime,
    unit: str,
    nopat_assumption: GreenwaldAnalystAssumption,
    invested_capital_assumption: GreenwaldAnalystAssumption,
    wacc_assumption: GreenwaldAnalystAssumption,
    reinvestment_rate_assumption: GreenwaldAnalystAssumption,
) -> GreenwaldValueCreationAnalysis:
    """Calculate ROIC, economic profit and implied growth from analyst inputs.

    This calculation does not derive NOPAT, invested capital, WACC or the
    reinvestment rate from SEC data. Those four inputs remain separately named,
    sourced and cutoff-matched analyst assumptions.
    """
    nopat = _numeric_assumption(nopat_assumption)
    invested_capital = _numeric_assumption(invested_capital_assumption)
    wacc = _numeric_assumption(wacc_assumption)
    reinvestment_rate = _numeric_assumption(reinvestment_rate_assumption)
    if invested_capital <= _ZERO:
        raise ValueError("invested capital must be positive")
    if wacc < _ZERO or wacc > _ONE:
        raise ValueError("WACC must be between zero and one")
    if reinvestment_rate < _ZERO or reinvestment_rate > _ONE:
        raise ValueError("reinvestment rate must be between zero and one")
    roic = nopat / invested_capital
    spread = roic - wacc
    return GreenwaldValueCreationAnalysis(
        as_of=as_of,
        unit=unit,
        nopat_assumption=nopat_assumption,
        invested_capital_assumption=invested_capital_assumption,
        wacc_assumption=wacc_assumption,
        reinvestment_rate_assumption=reinvestment_rate_assumption,
        return_on_invested_capital=roic,
        value_creation_spread=spread,
        economic_profit=spread * invested_capital,
        implied_growth_rate=roic * reinvestment_rate,
    )


__all__ = [
    "GreenwaldValueCreationAnalysis",
    "build_greenwald_value_creation_analysis",
]
