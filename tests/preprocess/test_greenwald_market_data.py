"""Offline tests for Yahoo market-data normalization."""

import unittest
from datetime import date, datetime, timezone
from decimal import Decimal

from quantmind.preprocess.greenwald_market_data import (
    MarketDataError,
    YahooFinanceMarketDataClient,
)


class _Index:
    def __init__(self, value):
        self.value = value

    def to_pydatetime(self):
        return self.value


class _Frame:
    empty = False

    def iterrows(self):
        return [
            (
                _Index(datetime(2025, 1, 2, 16, tzinfo=timezone.utc)),
                {
                    "Close": 100.0,
                    "Adj Close": 98.0,
                    "Dividends": 1.0,
                    "Stock Splits": 0.0,
                },
            ),
            (
                _Index(datetime(2025, 1, 3, 16, tzinfo=timezone.utc)),
                {
                    "Close": float("nan"),
                    "Adj Close": float("nan"),
                    "Dividends": 0.0,
                    "Stock Splits": 0.0,
                },
            ),
        ]


class _Ticker:
    def __init__(self, symbol):
        self.symbol = symbol
        self.calls = []

    def history(self, **kwargs):
        self.calls.append(kwargs)
        return _Frame()

    def get_info(self):
        return {
            "currency": "USD",
            "exchange": "NMS",
            "exchangeTimezoneName": "America/New_York",
        }


class YahooFinanceMarketDataTests(unittest.TestCase):
    def test_daily_history_preserves_raw_and_adjusted_close_separately(self):
        tickers = []

        def factory(symbol):
            ticker = _Ticker(symbol)
            tickers.append(ticker)
            return ticker

        bars = YahooFinanceMarketDataClient(ticker_factory=factory).history(
            "TEST",
            start=date(2025, 1, 1),
            end=date(2025, 1, 5),
        )

        self.assertEqual(len(bars), 1)
        self.assertEqual(bars[0].close, Decimal("100.0"))
        self.assertEqual(bars[0].adjusted_close, Decimal("98.0"))
        self.assertEqual(bars[0].dividends, Decimal("1.0"))
        self.assertEqual(bars[0].currency, "USD")
        self.assertEqual(bars[0].exchange, "NMS")
        self.assertEqual(bars[0].exchange_timezone, "America/New_York")
        self.assertEqual(bars[0].observed_at.tzinfo, timezone.utc)
        self.assertEqual(len(bars[0].content_sha256), 64)
        self.assertEqual(tickers[0].calls[0]["auto_adjust"], False)
        self.assertEqual(tickers[0].calls[0]["actions"], True)
        self.assertEqual(tickers[0].calls[0]["interval"], "1d")

    def test_invalid_metadata_shape_is_rejected(self):
        class InvalidMetadataTicker(_Ticker):
            def get_info(self):
                return None

        with self.assertRaisesRegex(MarketDataError, "invalid metadata"):
            YahooFinanceMarketDataClient(
                ticker_factory=InvalidMetadataTicker
            ).history("TEST", start=date(2025, 1, 1), end=date(2025, 1, 5))

    def test_invalid_date_range_is_rejected_before_provider_call(self):
        client = YahooFinanceMarketDataClient(
            ticker_factory=lambda _: self.fail("provider must not be called")
        )
        with self.assertRaisesRegex(ValueError, "start must be earlier"):
            client.history(
                "TEST",
                start=date(2025, 1, 2),
                end=date(2025, 1, 2),
            )

    def test_missing_currency_is_not_guessed(self):
        class MissingCurrencyTicker(_Ticker):
            def get_info(self):
                return {"exchangeTimezoneName": "UTC"}

        with self.assertRaisesRegex(MarketDataError, "valid currency"):
            YahooFinanceMarketDataClient(
                ticker_factory=MissingCurrencyTicker
            ).history(
                "TEST",
                start=date(2025, 1, 1),
                end=date(2025, 1, 5),
            )

    def test_empty_history_returns_no_observations(self):
        class EmptyFrame:
            empty = True

        class EmptyTicker(_Ticker):
            def history(self, **kwargs):
                return EmptyFrame()

        bars = YahooFinanceMarketDataClient(ticker_factory=EmptyTicker).history(
            "TEST",
            start=date(2025, 1, 1),
            end=date(2025, 1, 5),
        )
        self.assertEqual(bars, ())

    def test_provider_failure_is_wrapped(self):
        class FailingTicker(_Ticker):
            def history(self, **kwargs):
                raise OSError("network unavailable")

        with self.assertRaisesRegex(MarketDataError, "history request failed"):
            YahooFinanceMarketDataClient(ticker_factory=FailingTicker).history(
                "TEST",
                start=date(2025, 1, 1),
                end=date(2025, 1, 5),
            )

    def test_invalid_stock_split_is_reported(self):
        class InvalidSplitFrame:
            empty = False

            def iterrows(self):
                return [
                    (
                        _Index(datetime(2025, 1, 2, 16, tzinfo=timezone.utc)),
                        {
                            "Close": 100.0,
                            "Adj Close": 98.0,
                            "Dividends": 0.0,
                            "Stock Splits": "not-a-ratio",
                        },
                    )
                ]

        class InvalidSplitTicker(_Ticker):
            def history(self, **kwargs):
                return InvalidSplitFrame()

        with self.assertRaisesRegex(MarketDataError, "invalid stock split"):
            YahooFinanceMarketDataClient(
                ticker_factory=InvalidSplitTicker
            ).history("TEST", start=date(2025, 1, 1), end=date(2025, 1, 5))

    def test_invalid_exchange_timezone_is_not_guessed(self):
        class InvalidTimezoneTicker(_Ticker):
            def get_info(self):
                return {
                    "currency": "USD",
                    "exchangeTimezoneName": "Not/A_Timezone",
                }

        with self.assertRaisesRegex(
            MarketDataError, "invalid exchange timezone"
        ):
            YahooFinanceMarketDataClient(
                ticker_factory=InvalidTimezoneTicker
            ).history(
                "TEST",
                start=date(2025, 1, 1),
                end=date(2025, 1, 5),
            )

    def test_blank_symbol_is_rejected(self):
        client = YahooFinanceMarketDataClient(
            ticker_factory=lambda _: self.fail("provider must not be called")
        )
        with self.assertRaisesRegex(ValueError, "symbol must not be blank"):
            client.history(
                "  ",
                start=date(2025, 1, 1),
                end=date(2025, 1, 5),
            )


if __name__ == "__main__":
    unittest.main()
