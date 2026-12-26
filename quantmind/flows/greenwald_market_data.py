"""Convert provider-neutral market bars into canonical Greenwald observations."""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from typing import Literal, TypedDict

from quantmind.knowledge._base import SourceRef
from quantmind.knowledge.greenwald_case_bundle import GreenwaldCaseBundleArchive
from quantmind.knowledge.greenwald_margin_of_safety import (
    GreenwaldMarketPriceObservation,
)
from quantmind.knowledge.greenwald_research_case import (
    GreenwaldCaseMarketObservation,
)
from quantmind.preprocess.greenwald_market_data import MarketPriceBar

PriceBasis = Literal["raw_close", "adjusted_close"]


class _MarketProvenanceFields(TypedDict):
    price_basis: PriceBasis
    provider_close: Decimal
    adjusted_close: Decimal | None
    provider_symbol: str
    exchange: str | None
    exchange_timezone: str | None
    dividends: Decimal
    stock_splits: str | None
    retrieved_at: datetime


def _validate_price_basis(price_basis: PriceBasis) -> None:
    if price_basis not in ("raw_close", "adjusted_close"):
        raise ValueError("price_basis must be raw_close or adjusted_close")


def _selected_price(bar: MarketPriceBar, price_basis: PriceBasis) -> Decimal:
    """Select only the caller-requested price series; never substitute."""
    _validate_price_basis(price_basis)
    if price_basis == "raw_close":
        return bar.close
    if bar.adjusted_close is None:
        raise ValueError("adjusted close is unavailable for this observation")
    return bar.adjusted_close


def _source_ref(bar: MarketPriceBar) -> SourceRef:
    return SourceRef(
        kind="http",
        uri=bar.source_uri,
        fetched_at=bar.retrieved_at,
        content_hash=bar.content_sha256,
    )


def _market_provenance_fields(
    bar: MarketPriceBar,
    price_basis: PriceBasis,
) -> _MarketProvenanceFields:
    return {
        "price_basis": price_basis,
        "provider_close": bar.close,
        "adjusted_close": bar.adjusted_close,
        "provider_symbol": bar.symbol,
        "exchange": bar.exchange,
        "exchange_timezone": bar.exchange_timezone,
        "dividends": bar.dividends,
        "stock_splits": bar.stock_splits,
        "retrieved_at": bar.retrieved_at,
    }


def market_bar_to_greenwald_observation(
    bar: MarketPriceBar,
    *,
    company: str,
    price_basis: PriceBasis,
) -> GreenwaldMarketPriceObservation:
    """Map one explicit Yahoo price basis into the existing knowledge model."""
    if not company.strip():
        raise ValueError("company must not be blank")
    price = _selected_price(bar, price_basis)
    return GreenwaldMarketPriceObservation(
        company=company,
        as_of=bar.observed_at,
        price_per_share=price,
        currency=bar.currency,
        source=_source_ref(bar),
        evidence_id=(
            f"yahoo:{bar.symbol}:{bar.observed_at.isoformat()}:"
            f"{price_basis}:{bar.content_sha256}"
        ),
        **_market_provenance_fields(bar, price_basis),
    )


def market_bar_to_case_observation(
    bar: MarketPriceBar,
    *,
    price_basis: PriceBasis,
) -> GreenwaldCaseMarketObservation:
    """Map one explicit Yahoo price basis into the existing case manifest."""
    price = _selected_price(bar, price_basis)
    return GreenwaldCaseMarketObservation(
        price=price,
        currency=bar.currency,
        observed_at=bar.observed_at,
        source=_source_ref(bar),
        source_sha256=bar.content_sha256,
        **_market_provenance_fields(bar, price_basis),
    )


def append_market_bars_to_case_archive(
    archive: GreenwaldCaseBundleArchive,
    bars: tuple[MarketPriceBar, ...],
    *,
    price_basis: PriceBasis,
) -> GreenwaldCaseBundleArchive:
    """Append validated market bars without overwriting conflicting observations.

    Repeated retrievals with the same symbol, observation timestamp, price
    basis and content hash are idempotent. A changed provider response for an
    existing observation key is surfaced as a conflict for analyst review.
    """
    _validate_price_basis(price_basis)
    existing = list(archive.case.market_observations)
    by_key = {
        (item.provider_symbol, item.observed_at, item.price_basis): item
        for item in existing
        if item.provider_symbol is not None
    }
    added: list[GreenwaldCaseMarketObservation] = []
    for bar in bars:
        if bar.currency != archive.case.currency:
            raise ValueError(
                f"market currency {bar.currency} does not match case "
                f"currency {archive.case.currency}"
            )
        observation = market_bar_to_case_observation(
            bar, price_basis=price_basis
        )
        if observation.provider_symbol is None:
            raise ValueError(
                "provider symbol is required for market observation deduplication"
            )
        key = (
            observation.provider_symbol,
            observation.observed_at,
            observation.price_basis,
        )
        previous = by_key.get(key)
        if previous is not None:
            if previous.source_sha256 != observation.source_sha256:
                raise ValueError(
                    "market observation conflicts with an existing provider "
                    "symbol/date/price-basis record"
                )
            continue
        by_key[key] = observation
        added.append(observation)

    if not added:
        return archive

    payload = archive.case.model_dump(mode="python")
    payload["market_observations"] = [*existing, *added]
    updated_case = type(archive.case).model_validate(payload)
    return GreenwaldCaseBundleArchive(
        bundle_format_version=archive.bundle_format_version,
        case_sha256=updated_case.content_sha256,
        case=updated_case,
        artifacts=archive.artifacts,
    )
