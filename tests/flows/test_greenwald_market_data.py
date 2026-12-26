"""Tests for converting market bars into canonical Greenwald observations."""

import unittest
from datetime import datetime, timezone
from decimal import Decimal
from typing import Literal, cast

from quantmind.flows.greenwald_market_data import (
    market_bar_to_case_observation,
    market_bar_to_greenwald_observation,
)
from quantmind.preprocess.greenwald_market_data import MarketPriceBar


def _bar():
    return MarketPriceBar(
        symbol="TEST",
        exchange="NMS",
        exchange_timezone="America/New_York",
        currency="USD",
        observed_at=datetime(2025, 1, 2, 21, tzinfo=timezone.utc),
        retrieved_at=datetime(2025, 1, 3, 8, tzinfo=timezone.utc),
        close=Decimal("100"),
        adjusted_close=Decimal("98"),
        dividends=Decimal("1"),
        stock_splits=None,
        source_uri="https://finance.yahoo.com/quote/TEST/history/",
        content_sha256="a" * 64,
    )


class GreenwaldMarketDataMappingTests(unittest.TestCase):
    def test_raw_close_can_be_selected_and_provenance_is_retained(self):
        observation = market_bar_to_greenwald_observation(
            _bar(), company="Example Co", price_basis="raw_close"
        )
        self.assertEqual(observation.price_per_share, Decimal("100"))
        self.assertEqual(observation.price_basis, "raw_close")
        self.assertEqual(observation.provider_close, Decimal("100"))
        self.assertEqual(observation.adjusted_close, Decimal("98"))
        self.assertEqual(observation.provider_symbol, "TEST")
        self.assertEqual(observation.exchange, "NMS")
        self.assertEqual(observation.exchange_timezone, "America/New_York")
        self.assertEqual(observation.dividends, Decimal("1"))
        self.assertIsNone(observation.stock_splits)
        self.assertEqual(observation.as_of, _bar().observed_at)
        self.assertEqual(observation.retrieved_at, _bar().retrieved_at)
        self.assertEqual(observation.source.content_hash, "a" * 64)
        self.assertIn("raw_close", observation.evidence_id)

    def test_adjusted_close_requires_explicit_selection(self):
        observation = market_bar_to_greenwald_observation(
            _bar(), company="Example Co", price_basis="adjusted_close"
        )
        self.assertEqual(observation.price_per_share, Decimal("98"))
        self.assertEqual(observation.price_basis, "adjusted_close")
        self.assertEqual(observation.provider_close, Decimal("100"))
        self.assertEqual(observation.adjusted_close, Decimal("98"))

    def test_case_manifest_mapping_retains_price_basis_and_provenance(self):
        observation = market_bar_to_case_observation(
            _bar(), price_basis="adjusted_close"
        )
        self.assertEqual(observation.price, Decimal("98"))
        self.assertEqual(observation.price_basis, "adjusted_close")
        self.assertEqual(observation.provider_symbol, "TEST")
        self.assertEqual(observation.retrieved_at, _bar().retrieved_at)
        self.assertEqual(observation.source_sha256, "a" * 64)
        self.assertEqual(observation.exchange_timezone, "America/New_York")
        self.assertEqual(observation.dividends, Decimal("1"))

    def test_case_market_observation_legacy_payload_defaults_new_fields(self):
        observation = market_bar_to_case_observation(
            _bar(), price_basis="raw_close"
        )
        payload = observation.model_dump()
        for field in (
            "exchange_timezone",
            "dividends",
            "stock_splits",
            "provider_close",
            "adjusted_close",
        ):
            payload.pop(field, None)
        legacy = type(observation).model_validate(payload)
        self.assertIsNone(legacy.exchange_timezone)
        self.assertIsNone(legacy.dividends)
        self.assertIsNone(legacy.stock_splits)
        self.assertIsNone(legacy.provider_close)
        self.assertIsNone(legacy.adjusted_close)

    def test_invalid_price_basis_is_rejected_by_both_mappers(self):
        invalid_basis = cast(Literal["raw_close", "adjusted_close"], "close")
        with self.assertRaisesRegex(ValueError, "price_basis must be"):
            market_bar_to_greenwald_observation(
                _bar(), company="Example Co", price_basis=invalid_basis
            )
        with self.assertRaisesRegex(ValueError, "price_basis must be"):
            market_bar_to_case_observation(_bar(), price_basis=invalid_basis)

    def test_adjusted_close_is_not_substituted_when_missing(self):
        bar = _bar()
        bar = MarketPriceBar(**{**bar.__dict__, "adjusted_close": None})
        with self.assertRaisesRegex(
            ValueError, "adjusted close is unavailable"
        ):
            market_bar_to_greenwald_observation(
                bar, company="Example Co", price_basis="adjusted_close"
            )


if __name__ == "__main__":
    unittest.main()
