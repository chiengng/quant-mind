"""Tests for explicit-assumption Greenwald value-creation factors."""

import datetime  # noqa: I001
import decimal
import pydantic
import pytest

from quantmind.knowledge._base import SourceRef
from quantmind.knowledge.greenwald import GreenwaldAnalystAssumption
from quantmind.knowledge.greenwald_value_creation import (
    GreenwaldValueCreationAnalysis,
    build_greenwald_value_creation_analysis,
)


AS_OF = datetime.datetime(2026, 12, 24, tzinfo=datetime.timezone.utc)


def _assumption(name: str, value: str, unit: str) -> GreenwaldAnalystAssumption:
    return GreenwaldAnalystAssumption(
        name=name,
        value=value,
        unit=unit,
        rationale=f"Explicit analyst input: {name}.",
        as_of=AS_OF,
        source=SourceRef(
            kind="manual", uri=f"research://value-creation/{name}"
        ),
    )


def _build(**overrides):
    values = {
        "as_of": AS_OF,
        "unit": "USD millions",
        "nopat_assumption": _assumption("nopat", "120", "USD millions"),
        "invested_capital_assumption": _assumption(
            "invested_capital", "1000", "USD millions"
        ),
        "wacc_assumption": _assumption("wacc", "0.08", "ratio"),
        "reinvestment_rate_assumption": _assumption(
            "reinvestment_rate", "0.40", "ratio"
        ),
    }
    values.update(overrides)
    return build_greenwald_value_creation_analysis(**values)


def test_calculates_roic_spread_economic_profit_and_growth():
    result = _build()
    assert result.return_on_invested_capital == decimal.Decimal("0.12")
    assert result.value_creation_spread == decimal.Decimal("0.04")
    assert result.economic_profit == decimal.Decimal("40.00")
    assert result.implied_growth_rate == decimal.Decimal("0.048")


def test_negative_nopat_remains_negative():
    result = _build(
        nopat_assumption=_assumption("nopat", "-20", "USD millions")
    )
    assert result.return_on_invested_capital == decimal.Decimal("-0.02")
    assert result.economic_profit == decimal.Decimal("-100.00")
    assert result.implied_growth_rate == decimal.Decimal("-0.008")


def test_units_and_cutoff_must_match():
    with pytest.raises(ValueError, match="same monetary unit"):
        _build(
            invested_capital_assumption=_assumption(
                "invested_capital", "1000", "EUR millions"
            )
        )
    stale = GreenwaldAnalystAssumption(
        name="wacc",
        value="0.08",
        unit="ratio",
        rationale="Stale cost of capital.",
        as_of=datetime.datetime(2025, 12, 24, tzinfo=datetime.timezone.utc),
        source=SourceRef(kind="manual", uri="research://stale-wacc"),
    )
    with pytest.raises(ValueError, match="share one cutoff"):
        _build(wacc_assumption=stale)


def test_wacc_must_be_positive_but_reinvestment_rate_is_not_capped():
    with pytest.raises(ValueError, match="WACC must be positive"):
        _build(wacc_assumption=_assumption("wacc", "0", "ratio"))
    result = _build(
        reinvestment_rate_assumption=_assumption(
            "reinvestment_rate", "1.2", "ratio"
        )
    )
    assert result.implied_growth_rate == decimal.Decimal("0.144")


def test_output_rejects_tampered_calculation():
    result = _build()
    with pytest.raises(pydantic.ValidationError):
        GreenwaldValueCreationAnalysis.model_validate(
            {
                **result.model_dump(),
                "economic_profit": result.economic_profit
                + decimal.Decimal("1"),
            }
        )
