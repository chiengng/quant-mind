"""Yahoo daily-price acquisition behind a provider-neutral market-data contract.

The optional yfinance dependency is imported only when a client is used. This
module is deliberately independent of quantmind.knowledge so acquisition stays
below the canonical knowledge layer.
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from datetime import date, datetime, timezone
from decimal import Decimal, InvalidOperation
from importlib import import_module
from typing import Any
from zoneinfo import ZoneInfo


class MarketDataError(RuntimeError):
    """Raised when a market-data request cannot be completed safely."""


@dataclass(frozen=True)
class MarketPriceBar:
    """Yahoo Close series with auto_adjust=False plus separately labelled adjusted close."""

    symbol: str
    exchange: str | None
    exchange_timezone: str | None
    currency: str
    observed_at: datetime
    retrieved_at: datetime
    close: Decimal
    adjusted_close: Decimal | None
    dividends: Decimal
    stock_splits: str | None
    source_uri: str
    content_sha256: str


class YahooFinanceMarketDataClient:
    """Fetch Yahoo daily history; never silently auto-adjust or fill missing prices."""

    def __init__(self, *, ticker_factory: Any | None = None) -> None:
        self._ticker_factory = ticker_factory

    def _factory(self) -> Any:
        if self._ticker_factory is not None:
            return self._ticker_factory
        try:
            yfinance = import_module("yfinance")
        except ImportError as exc:
            raise MarketDataError(
                "Yahoo acquisition requires installing the optional yfinance package"
            ) from exc
        return yfinance.Ticker

    def history(
        self,
        symbol: str,
        *,
        start: date,
        end: date,
    ) -> tuple[MarketPriceBar, ...]:
        """Return daily bars in [start, end); no forward-fill or zero substitution."""
        symbol = symbol.strip()
        if not symbol:
            raise ValueError("symbol must not be blank")
        if start >= end:
            raise ValueError("start must be earlier than end")

        ticker = self._factory()(symbol)
        try:
            frame = ticker.history(
                start=start.isoformat(),
                end=end.isoformat(),
                interval="1d",
                auto_adjust=False,
                actions=True,
                repair=False,
                keepna=True,
            )
            info = ticker.get_info()
        except Exception as exc:
            raise MarketDataError(
                f"Yahoo history request failed for {symbol}"
            ) from exc

        if not isinstance(info, dict):
            raise MarketDataError(
                f"Yahoo returned invalid metadata for {symbol}"
            )

        currency = str(info.get("currency") or "").upper()
        if len(currency) != 3 or not currency.isalpha():
            raise MarketDataError(
                f"Yahoo did not return a valid currency for {symbol}"
            )
        exchange = info.get("exchange")
        exchange = str(exchange).strip() if exchange else None
        timezone_name = info.get("exchangeTimezoneName")
        try:
            market_tz = ZoneInfo(str(timezone_name)) if timezone_name else None
        except Exception as exc:
            raise MarketDataError(
                f"Yahoo returned an invalid exchange timezone for {symbol}"
            ) from exc

        retrieved_at = datetime.now(timezone.utc)
        source_uri = f"https://finance.yahoo.com/quote/{symbol}/history/"
        bars: list[MarketPriceBar] = []
        if frame is None or frame.empty:
            return ()

        for index, row in frame.iterrows():
            close_value = row.get("Close")
            if close_value is None or _is_missing(close_value):
                continue
            try:
                close = Decimal(str(close_value))
                adjusted_value = row.get("Adj Close")
                adjusted = (
                    None
                    if adjusted_value is None or _is_missing(adjusted_value)
                    else Decimal(str(adjusted_value))
                )
                dividend_value = row.get("Dividends", 0)
                dividends = (
                    Decimal("0")
                    if dividend_value is None or _is_missing(dividend_value)
                    else Decimal(str(dividend_value))
                )
            except (InvalidOperation, ValueError) as exc:
                raise MarketDataError(
                    f"Yahoo returned a non-numeric price for {symbol}"
                ) from exc
            if not close.is_finite() or close <= 0:
                continue
            if adjusted is not None and (
                not adjusted.is_finite() or adjusted <= 0
            ):
                adjusted = None
            if not dividends.is_finite() or dividends < 0:
                raise MarketDataError(
                    f"Yahoo returned invalid dividends for {symbol}"
                )

            stamp = (
                index.to_pydatetime()
                if hasattr(index, "to_pydatetime")
                else index
            )
            if not isinstance(stamp, datetime):
                raise MarketDataError(
                    "Yahoo history index is not datetime-like"
                )
            if stamp.tzinfo is None and market_tz is None:
                raise MarketDataError(
                    f"Yahoo omitted exchange timezone for naive daily bars: {symbol}"
                )
            observed_at = (
                stamp.replace(tzinfo=market_tz)
                if stamp.tzinfo is None
                else stamp
            ).astimezone(timezone.utc)
            session_date = (
                observed_at.astimezone(market_tz).date()
                if market_tz is not None
                else stamp.date()
            )
            if not (start <= session_date < end):
                continue

            split_value = row.get("Stock Splits")
            try:
                split_ratio = (
                    None
                    if split_value is None or _is_missing(split_value)
                    else Decimal(str(split_value))
                )
            except (InvalidOperation, ValueError) as exc:
                raise MarketDataError(
                    f"Yahoo returned an invalid stock split for {symbol}"
                ) from exc
            if split_ratio is not None and (
                not split_ratio.is_finite() or split_ratio < 0
            ):
                raise MarketDataError(
                    f"Yahoo returned an invalid stock split for {symbol}"
                )
            split_text = (
                None
                if split_ratio is None or split_ratio == 0
                else str(split_ratio)
            )
            canonical = {
                "symbol": symbol,
                "exchange": exchange,
                "exchange_timezone": str(timezone_name)
                if timezone_name
                else None,
                "currency": currency,
                "observed_at": observed_at.isoformat(),
                "close": str(close),
                "adjusted_close": str(adjusted)
                if adjusted is not None
                else None,
                "dividends": str(dividends),
                "stock_splits": split_text,
            }
            digest = hashlib.sha256(
                json.dumps(
                    canonical, sort_keys=True, separators=(",", ":")
                ).encode()
            ).hexdigest()
            bars.append(
                MarketPriceBar(
                    symbol=symbol,
                    exchange=exchange,
                    exchange_timezone=(
                        str(timezone_name) if timezone_name else None
                    ),
                    currency=currency,
                    observed_at=observed_at,
                    retrieved_at=retrieved_at,
                    close=close,
                    adjusted_close=adjusted,
                    dividends=dividends,
                    stock_splits=split_text,
                    source_uri=source_uri,
                    content_sha256=digest,
                )
            )
        return tuple(sorted(bars, key=lambda bar: bar.observed_at))


def _is_missing(value: Any) -> bool:
    """Recognize pandas/numpy missing scalar values without importing them."""
    try:
        result = value != value
        return bool(result)
    except (TypeError, ValueError):
        return False
