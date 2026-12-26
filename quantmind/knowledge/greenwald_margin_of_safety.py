"""Evidence-linked Greenwald market-price and margin-of-safety comparison."""

from datetime import datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from quantmind.knowledge._base import SourceRef
from quantmind.knowledge.greenwald import GreenwaldAnalystAssumption
from quantmind.knowledge.greenwald_franchise_value import (
    GreenwaldFranchiseValueAnalysis,
)

_DIMENSIONLESS_UNITS = {"1", "ratio", "dimensionless"}


class GreenwaldMarketPriceObservation(BaseModel):
    """Explicit market-price observation with source and date provenance."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    company: str = Field(min_length=1)
    as_of: datetime
    price_per_share: Decimal = Field(gt=0)
    currency: str = Field(pattern=r"^[A-Za-z]{3}$")
    source: SourceRef
    evidence_id: str
    price_basis: Literal["raw_close", "adjusted_close"] = "raw_close"
    provider_close: Decimal | None = None
    adjusted_close: Decimal | None = None
    provider_symbol: str | None = None
    exchange: str | None = None
    exchange_timezone: str | None = None
    dividends: Decimal | None = None
    stock_splits: str | None = None
    retrieved_at: datetime | None = None

    @model_validator(mode="after")
    def validate_evidence_id(self) -> "GreenwaldMarketPriceObservation":
        if not self.company.strip():
            raise ValueError("market-price company must not be blank")
        if not self.evidence_id.strip():
            raise ValueError("market-price evidence_id must not be blank")
        if (
            self.provider_symbol is not None
            and not self.provider_symbol.strip()
        ):
            raise ValueError("provider_symbol must not be blank")
        if self.exchange is not None and not self.exchange.strip():
            raise ValueError("exchange must not be blank")
        if (
            self.exchange_timezone is not None
            and not self.exchange_timezone.strip()
        ):
            raise ValueError("exchange_timezone must not be blank")
        for field_name in ("provider_close", "adjusted_close"):
            value = getattr(self, field_name)
            if value is not None and (not value.is_finite() or value <= 0):
                raise ValueError(f"{field_name} must be finite and positive")
        if self.price_basis == "raw_close" and self.provider_close is not None:
            if self.price_per_share != self.provider_close:
                raise ValueError(
                    "price must equal provider_close for raw_close"
                )
        if (
            self.price_basis == "adjusted_close"
            and self.adjusted_close is not None
        ):
            if self.price_per_share != self.adjusted_close:
                raise ValueError(
                    "price must equal adjusted_close for adjusted_close basis"
                )
        if self.dividends is not None and (
            not self.dividends.is_finite() or self.dividends < 0
        ):
            raise ValueError("dividends must be a finite non-negative amount")
        if self.stock_splits is not None and not self.stock_splits.strip():
            raise ValueError("stock_splits must not be blank")
        if self.retrieved_at is not None and (
            self.retrieved_at.tzinfo is None
            or self.retrieved_at.utcoffset() is None
        ):
            raise ValueError("retrieved_at must be timezone-aware")
        return self


class GreenwaldMarginOfSafetyAnalysis(BaseModel):
    """Mechanical price/reference comparison, never a buy/sell recommendation."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    item_type: Literal["greenwald_margin_of_safety_analysis"] = (
        "greenwald_margin_of_safety_analysis"
    )
    company: str = Field(min_length=1)
    as_of: datetime
    # Optional for backwards compatibility; None means the legacy same-cutoff case.
    market_price_as_of: datetime | None = None
    reference_basis: Literal["reproduction", "earnings_power"]
    currency: str = Field(pattern=r"^[A-Za-z]{3}$")
    market_price_per_share: Decimal = Field(gt=0)
    reference_value_per_share: Decimal
    required_margin_of_safety: Decimal = Field(ge=0, le=1)
    maximum_entry_price_per_share: Decimal | None
    implied_discount_to_reference: Decimal | None
    status: Literal[
        "meets_threshold", "does_not_meet_threshold", "not_assessed"
    ]
    market_price_evidence_id: str = Field(min_length=1)
    valuation_evidence_ids: list[str] = Field(min_length=1)
    assumption_names: list[str] = Field(min_length=1)
    margin_of_safety_assumption: GreenwaldAnalystAssumption

    @model_validator(mode="after")
    def validate_comparison_arithmetic(
        self,
    ) -> "GreenwaldMarginOfSafetyAnalysis":
        """Prevent directly constructed outputs from contradicting their inputs."""
        if not self.company.strip():
            raise ValueError("margin-of-safety company must not be blank")
        for field_name in ("valuation_evidence_ids", "assumption_names"):
            values = getattr(self, field_name)
            if any(not value.strip() for value in values):
                raise ValueError(f"{field_name} must not contain blank values")
            if len(values) != len(set(values)):
                raise ValueError(f"{field_name} must be unique")
        if not self.market_price_evidence_id.strip():
            raise ValueError("market_price_evidence_id must not be blank")
        if not self.margin_of_safety_assumption.name.strip():
            raise ValueError(
                "margin-of-safety assumption name must not be blank"
            )
        if (
            self.market_price_as_of is not None
            and self.market_price_as_of < self.as_of
        ):
            raise ValueError(
                "market-price observation must not predate valuation cutoff"
            )
        if (
            self.margin_of_safety_assumption.unit or ""
        ).strip().casefold() not in _DIMENSIONLESS_UNITS:
            raise ValueError(
                "margin-of-safety assumption unit must be dimensionless"
            )
        if (
            Decimal(self.margin_of_safety_assumption.value)
            != self.required_margin_of_safety
        ):
            raise ValueError(
                "margin-of-safety assumption value must match required margin"
            )
        if self.margin_of_safety_assumption.name not in self.assumption_names:
            raise ValueError(
                "margin-of-safety assumption name must be retained"
            )
        if self.margin_of_safety_assumption.as_of != self.as_of:
            raise ValueError(
                "margin-of-safety assumption cutoff must match analysis"
            )
        if self.reference_value_per_share <= 0:
            if (
                self.status != "not_assessed"
                or self.maximum_entry_price_per_share is not None
                or self.implied_discount_to_reference is not None
            ):
                raise ValueError(
                    "non-positive reference values must be not_assessed "
                    "without derived thresholds"
                )
            return self
        expected_maximum = self.reference_value_per_share * (
            Decimal("1") - self.required_margin_of_safety
        )
        expected_discount = Decimal("1") - (
            self.market_price_per_share / self.reference_value_per_share
        )
        expected_status = (
            "meets_threshold"
            if self.market_price_per_share <= expected_maximum
            else "does_not_meet_threshold"
        )
        if self.maximum_entry_price_per_share != expected_maximum:
            raise ValueError(
                "maximum entry price does not match required margin"
            )
        if self.implied_discount_to_reference != expected_discount:
            raise ValueError(
                "implied discount does not match market/reference values"
            )
        if self.status != expected_status:
            raise ValueError(
                "status does not match the margin-of-safety threshold"
            )
        return self


def build_greenwald_margin_of_safety_analysis(
    valuation: GreenwaldFranchiseValueAnalysis,
    market_price: GreenwaldMarketPriceObservation,
    *,
    reference_basis: Literal["reproduction", "earnings_power"],
    margin_of_safety_assumption: GreenwaldAnalystAssumption,
    allow_subsequent_market_price: bool = False,
) -> GreenwaldMarginOfSafetyAnalysis:
    """Compare a dated market price with one explicit per-share reference.

    The market price and valuation must share the same information cutoff and
    currency unless a later market observation is explicitly enabled. In that
    case, the valuation cutoff remains the analysis `as_of` and the separate
    market-price timestamp is retained. A price observation before the
    valuation cutoff is never accepted. A non-positive reference value is
    reported as not assessed rather than turned into an entry-price threshold.
    """
    if valuation.company.casefold() != market_price.company.casefold():
        raise ValueError("valuation and market-price company names must match")
    if valuation.as_of != market_price.as_of:
        if not allow_subsequent_market_price:
            raise ValueError(
                "valuation and market-price cutoffs must match unless "
                "allow_subsequent_market_price=True is set"
            )
        if market_price.as_of < valuation.as_of:
            raise ValueError(
                "market-price observation must not predate valuation cutoff"
            )
    valuation_currency = valuation.unit.split(maxsplit=1)[0]
    if valuation_currency.upper() != market_price.currency.upper():
        raise ValueError("market-price currency must match valuation currency")
    required_margin_of_safety = Decimal(margin_of_safety_assumption.value)
    if not Decimal("0") <= required_margin_of_safety <= Decimal("1"):
        raise ValueError(
            "required margin of safety must be between zero and one"
        )
    if margin_of_safety_assumption.as_of != valuation.as_of:
        raise ValueError(
            "margin-of-safety assumption cutoff must match valuation"
        )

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
        market_price_as_of=market_price.as_of,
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
        margin_of_safety_assumption=margin_of_safety_assumption,
        assumption_names=list(
            dict.fromkeys(
                valuation.assumption_names + [margin_of_safety_assumption.name]
            )
        ),
    )
