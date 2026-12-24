"""Evidence-linked Greenwald market-price and margin-of-safety comparison."""

from datetime import datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from quantmind.knowledge._base import SourceRef
from quantmind.knowledge.greenwald_franchise_value import (
    GreenwaldFranchiseValueAnalysis,
)


class GreenwaldMarketPriceObservation(BaseModel):
    """Explicit market-price observation with source and date provenance."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    company: str = Field(min_length=1)
    as_of: datetime
    price_per_share: Decimal = Field(gt=0)
    currency: str = Field(min_length=3, max_length=3)
    source: SourceRef
    evidence_id: str = Field(min_length=1)


class GreenwaldMarginOfSafetyAnalysis(BaseModel):
    """Mechanical price/reference comparison, never a buy/sell recommendation."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    item_type: Literal["greenwald_margin_of_safety_analysis"] = (
        "greenwald_margin_of_safety_analysis"
    )
    company: str = Field(min_length=1)
    as_of: datetime
    reference_basis: Literal["reproduction", "earnings_power"]
    currency: str = Field(min_length=3, max_length=3)
    market_price_per_share: Decimal = Field(gt=0)
    reference_value_per_share: Decimal
    required_margin_of_safety: Decimal = Field(ge=0, le=1)
    maximum_entry_price_per_share: Decimal | None
    implied_discount_to_reference: Decimal | None
    status: Literal["meets_threshold", "does_not_meet_threshold", "not_assessed"]
    market_price_evidence_id: str = Field(min_length=1)
    valuation_evidence_ids: list[str] = Field(min_length=1)
    assumption_names: list[str] = Field(min_length=1)


def build_greenwald_margin_of_safety_analysis(
    valuation: GreenwaldFranchiseValueAnalysis,
    market_price: GreenwaldMarketPriceObservation,
    *,
    reference_basis: Literal["reproduction", "earnings_power"],
    required_margin_of_safety: Decimal,
    margin_of_safety_assumption_name: str,
) -> GreenwaldMarginOfSafetyAnalysis:
    """Compare a dated market price with one explicit per-share reference.

    The market price and valuation must share the same information cutoff and
    currency. A non-positive reference value is reported as not assessed rather
    than turned into an entry-price threshold. No recommendation is inferred.
    """
    if valuation.company.casefold() != market_price.company.casefold():
        raise ValueError("valuation and market-price company names must match")
    if valuation.as_of != market_price.as_of:
        raise ValueError("valuation and market-price information cutoffs must match")
    if not valuation.unit.startswith(market_price.currency):
        raise ValueError("market-price currency must match valuation currency")
    if not margin_of_safety_assumption_name.strip():
        raise ValueError("margin-of-safety assumption name is required")
    if not Decimal("0") <= required_margin_of_safety <= Decimal("1"):
        raise ValueError("required margin of safety must be between zero and one")

    reference_value = (
        valuation.reproduction_value_per_share
        if reference_basis == "reproduction"
        else valuation.earnings_power_value_per_share
    )
    if reference_value <= 0:
        maximum_entry_price = None
        implied_discount = None
        status: Literal[
            "meets_threshold", "does_not_meet_threshold", "not_assessed"
        ] = "not_assessed"
    else:
        maximum_entry_price = reference_value * (
            Decimal("1") - required_margin_of_safety
        )
        implied_discount = Decimal("1") - (
            market_price.price_per_share / reference_value
        )
        status = (
            "meets_threshold"
            if market_price.price_per_share <= maximum_entry_price
            else "does_not_meet_threshold"
        )

    return GreenwaldMarginOfSafetyAnalysis(
        company=valuation.company,
        as_of=valuation.as_of,
        reference_basis=reference_basis,
        currency=market_price.currency,
        market_price_per_share=market_price.price_per_share,
        reference_value_per_share=reference_value,
        required_margin_of_safety=required_margin_of_safety,
        maximum_entry_price_per_share=maximum_entry_price,
        implied_discount_to_reference=implied_discount,
        status=status,
        market_price_evidence_id=market_price.evidence_id,
        valuation_evidence_ids=valuation.evidence_ids,
        assumption_names=list(
            dict.fromkeys(
                valuation.assumption_names + [margin_of_safety_assumption_name]
            )
        ),
    )
