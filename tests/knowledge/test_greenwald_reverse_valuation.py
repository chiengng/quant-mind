"""Tests for reverse Greenwald valuation currency alignment."""

import unittest
from datetime import datetime, timezone
from decimal import Decimal

from pydantic import ValidationError

from quantmind.knowledge._base import SourceRef
from quantmind.knowledge.greenwald import EarningsPowerValuation
from quantmind.knowledge.greenwald_margin_of_safety import (
    GreenwaldMarketPriceObservation,
)
from quantmind.knowledge.greenwald_reverse_valuation import (
    GreenwaldReverseValuationResult,
    build_greenwald_reverse_valuation,
)
from quantmind.knowledge.greenwald_valuation import (
    GreenwaldEarningsPowerBridge,
)


def _bridge():
    as_of = datetime(2026, 12, 24, tzinfo=timezone.utc)
    return GreenwaldEarningsPowerBridge(
        metric_name="Operating earnings",
        period="FY2025",
        unit="USD millions",
        valuation=EarningsPowerValuation(
            as_of=as_of,
            source=SourceRef(kind="manual", uri="research://epv"),
            company="Example Co",
            reported_operating_earnings=Decimal("100"),
            normalized_tax_rate=Decimal("0.25"),
            maintenance_capex_after_tax=Decimal("10"),
            capitalization_rate=Decimal("0.10"),
            net_debt=Decimal("20"),
            diluted_shares=Decimal("10"),
        ),
        evidence_ids=["sec:operating-earnings"],
        assumption_names=[
            "tax",
            "maintenance",
            "cap_rate",
            "net_debt",
            "shares",
        ],
    )


def _price(**overrides):
    values = {
        "company": "Example Co",
        "as_of": datetime(2026, 12, 24, tzinfo=timezone.utc),
        "price_per_share": Decimal("12"),
        "currency": "USD",
        "source": SourceRef(kind="manual", uri="research://market-price"),
        "evidence_id": "market:close",
    }
    values.update(overrides)
    return GreenwaldMarketPriceObservation(**values)


class GreenwaldReverseValuationTests(unittest.TestCase):
    def test_builds_reverse_valuation_with_matching_currency(self):
        result = build_greenwald_reverse_valuation(_bridge(), _price())

        self.assertEqual(result.implied_equity_value, Decimal("120"))
        self.assertEqual(result.implied_enterprise_value, Decimal("140"))
        self.assertEqual(result.earnings_power.valuation.company, "Example Co")

    def test_rejects_market_price_currency_mismatch(self):
        with self.assertRaisesRegex(ValueError, "currency must match EPV"):
            build_greenwald_reverse_valuation(
                _bridge(), _price(currency="EUR")
            )

    def test_serialized_result_rejects_market_price_currency_mismatch(self):
        result = build_greenwald_reverse_valuation(_bridge(), _price())
        payload = result.model_dump()
        payload["market_price"]["currency"] = "EUR"

        with self.assertRaisesRegex(
            ValidationError, "currency must match EPV"
        ):
            GreenwaldReverseValuationResult.model_validate(payload)


if __name__ == "__main__":
    unittest.main()
