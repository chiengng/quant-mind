"""Convert provider-neutral market bars into canonical Greenwald observations."""

from __future__ import annotations

from typing import Literal

from quantmind.knowledge._base import SourceRef
from quantmind.knowledge.greenwald_margin_of_safety import (
    GreenwaldMarketPriceObservation,
)
from quantmind.knowledge.greenwald_research_case import (
    GreenwaldCaseMarketObservation,
)
from quantmind.preprocess.greenwald_market_data import MarketPriceBar


def market_bar_to_greenwald_observation(
    bar: MarketPriceBar,
    *,
    company: str,
    price_basis: Literal["raw_close", "adjusted_close"],
) -> GreenwaldMarketPriceObservation:
    """Map one explicit Yahoo price basis into the existing knowledge model."""
    if not company.strip():
        raise ValueError("company must not be blank")
    if price_basis not in ("raw_close", "adjusted_close"):
        raise ValueError("price_basis must be raw_close or adjusted_close")
    if price_basis == "adjusted_close":
        if bar.adjusted_close is None:
            raise ValueError(
                "adjusted close is unavailable for this observation"
            )
        price = bar.adjusted_close
    else:
        price = bar.close

    return GreenwaldMarketPriceObservation(
        company=company,
        as_of=bar.observed_at,
        price_per_share=price,
        currency=bar.currency,
        source=SourceRef(
            kind="http",
            uri=bar.source_uri,
            fetched_at=bar.retrieved_at,
            content_hash=bar.content_sha256,
        ),
        evidence_id=(
            f"yahoo:{bar.symbol}:{bar.observed_at.isoformat()}:"
            f"{price_basis}:{bar.content_sha256}"
        ),
        price_basis=price_basis,
        provider_close=bar.close,
        adjusted_close=bar.adjusted_close,
        provider_symbol=bar.symbol,
        exchange=bar.exchange,
        exchange_timezone=bar.exchange_timezone,
        dividends=bar.dividends,
        stock_splits=bar.stock_splits,
        retrieved_at=bar.retrieved_at,
    )


def market_bar_to_case_observation(
    bar: MarketPriceBar,
    *,
    price_basis: Literal["raw_close", "adjusted_close"],
) -> GreenwaldCaseMarketObservation:
    """Map one explicit Yahoo price basis into the existing case manifest."""
    if price_basis not in ("raw_close", "adjusted_close"):
        raise ValueError("price_basis must be raw_close or adjusted_close")
    if price_basis == "adjusted_close":
        if bar.adjusted_close is None:
            raise ValueError(
                "adjusted close is unavailable for this observation"
            )
        price = bar.adjusted_close
    else:
        price = bar.close

    return GreenwaldCaseMarketObservation(
        price=price,
        currency=bar.currency,
        observed_at=bar.observed_at,
        source=SourceRef(
            kind="http",
            uri=bar.source_uri,
            fetched_at=bar.retrieved_at,
            content_hash=bar.content_sha256,
        ),
        source_sha256=bar.content_sha256,
        price_basis=price_basis,
        provider_close=bar.close,
        adjusted_close=bar.adjusted_close,
        provider_symbol=bar.symbol,
        exchange=bar.exchange,
        exchange_timezone=bar.exchange_timezone,
        dividends=bar.dividends,
        stock_splits=bar.stock_splits,
        retrieved_at=bar.retrieved_at,
    )
