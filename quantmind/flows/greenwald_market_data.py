"""Convert provider-neutral market bars into canonical Greenwald observations."""

from __future__ import annotations

from typing import Literal

from quantmind.knowledge._base import SourceRef
from quantmind.knowledge.greenwald_margin_of_safety import (
    GreenwaldMarketPriceObservation,
)
from quantmind.preprocess.greenwald_market_data import MarketPriceBar


def market_bar_to_greenwald_observation(
    bar: MarketPriceBar,
    *,
    company: str,
    price_basis: Literal["raw_close", "adjusted_close"] = "raw_close",
) -> GreenwaldMarketPriceObservation:
    """Map one explicit Yahoo price basis into the existing knowledge model."""
    if not company.strip():
        raise ValueError("company must not be blank")
    if price_basis == "adjusted_close":
        if bar.adjusted_close is None:
            raise ValueError("adjusted close is unavailable for this observation")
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
        provider_symbol=bar.symbol,
        exchange=bar.exchange,
        retrieved_at=bar.retrieved_at,
    )
