"""Tests for appending Yahoo market observations to Greenwald case archives."""

import tempfile
import unittest
from dataclasses import replace
from datetime import date, datetime, timezone
from decimal import Decimal
from pathlib import Path
from typing import Literal, cast

from quantmind.flows.greenwald_market_data import (
    append_market_bars_to_case_archive,
)
from quantmind.knowledge.greenwald_case_bundle import (
    GreenwaldCaseBundleArchive,
    export_greenwald_case_bundle,
    load_greenwald_case_bundle_archive,
)
from quantmind.knowledge.greenwald_case_report import (
    render_greenwald_case_report,
)
from quantmind.knowledge.greenwald_research_case import (
    GreenwaldCaseSourceFamily,
    GreenwaldResearchCase,
)
from quantmind.preprocess.greenwald_market_data import MarketPriceBar


def _bar(*, currency="USD", content_sha256="a" * 64):
    return MarketPriceBar(
        symbol="TEST",
        exchange="NMS",
        exchange_timezone="America/New_York",
        currency=currency,
        observed_at=datetime(2025, 1, 2, 21, tzinfo=timezone.utc),
        retrieved_at=datetime(2025, 1, 3, 8, tzinfo=timezone.utc),
        close=Decimal("100"),
        adjusted_close=Decimal("98"),
        dividends=Decimal("1"),
        stock_splits="2.0",
        source_uri="https://finance.yahoo.com/quote/TEST/history/",
        content_sha256=content_sha256,
    )


def _archive():
    case = GreenwaldResearchCase(
        case_id="example-co-fy2024",
        created_at=datetime(2025, 1, 3, tzinfo=timezone.utc),
        issuer_cik="0000000123",
        issuer_name="Example Co",
        information_cutoff=date(2024, 12, 31),
        valuation_date=date(2025, 1, 3),
        reporting_period="FY2024",
        period_type="fiscal_year",
        currency="USD",
        monetary_unit="USD millions",
        share_unit="million shares",
        source_snapshot_sha256="b" * 64,
        source_manifest_sha256="c" * 64,
        source_families=(
            GreenwaldCaseSourceFamily(
                source_family="sec",
                status="collected",
                records_collected=0,
            ),
        ),
    )
    return GreenwaldCaseBundleArchive(
        case_sha256=case.content_sha256,
        case=case,
    )


class AppendMarketBarsTests(unittest.TestCase):
    def test_appends_complete_market_observation_provenance(self):
        updated = append_market_bars_to_case_archive(
            _archive(), (_bar(),), price_basis="adjusted_close"
        )
        observation = updated.case.market_observations[0]
        self.assertEqual(observation.price, Decimal("98"))
        self.assertEqual(observation.price_basis, "adjusted_close")
        self.assertEqual(observation.provider_close, Decimal("100"))
        self.assertEqual(observation.adjusted_close, Decimal("98"))
        self.assertEqual(observation.provider_symbol, "TEST")
        self.assertEqual(observation.exchange_timezone, "America/New_York")
        self.assertEqual(observation.dividends, Decimal("1"))
        self.assertEqual(observation.stock_splits, "2.0")
        self.assertEqual(observation.retrieved_at, _bar().retrieved_at)

    def test_archive_roundtrip_and_report_preserve_full_market_provenance(self):
        updated = append_market_bars_to_case_archive(
            _archive(), (_bar(),), price_basis="adjusted_close"
        )
        with tempfile.TemporaryDirectory() as directory:
            archive_path = Path(directory) / "case.json"
            export_greenwald_case_bundle(
                updated.case, archive_path, artifacts=updated.artifacts
            )
            restored = load_greenwald_case_bundle_archive(archive_path)

        report = render_greenwald_case_report(restored)
        self.assertIn("adjusted_close", report)
        self.assertIn("Provider close", report)
        self.assertIn("Adjusted close", report)
        self.assertIn("100", report)
        self.assertIn("98", report)
        self.assertIn("TEST", report)
        self.assertIn("NMS", report)
        self.assertIn("America/New_York", report)
        self.assertIn("1", report)
        self.assertIn("2.0", report)
        self.assertIn("https://finance.yahoo.com/quote/TEST/history/", report)
        self.assertIn("a" * 64, report)

    def test_identical_retrieval_is_idempotent(self):
        archive = _archive()
        once = append_market_bars_to_case_archive(
            archive, (_bar(),), price_basis="raw_close"
        )
        twice = append_market_bars_to_case_archive(
            once, (_bar(),), price_basis="raw_close"
        )
        self.assertEqual(len(twice.case.market_observations), 1)
        self.assertEqual(twice.case.content_sha256, once.case.content_sha256)

    def test_changed_response_for_existing_key_is_a_conflict(self):
        once = append_market_bars_to_case_archive(
            _archive(), (_bar(),), price_basis="raw_close"
        )
        changed = replace(_bar(), content_sha256="d" * 64)
        with self.assertRaisesRegex(ValueError, "conflicts with an existing"):
            append_market_bars_to_case_archive(
                once, (changed,), price_basis="raw_close"
            )

    def test_invalid_price_basis_is_rejected(self):
        invalid_basis = cast(Literal["raw_close", "adjusted_close"], "close")
        with self.assertRaisesRegex(ValueError, "price_basis must be"):
            append_market_bars_to_case_archive(
                _archive(), (_bar(),), price_basis=invalid_basis
            )

    def test_currency_must_match_case_currency(self):
        with self.assertRaisesRegex(ValueError, "does not match case currency"):
            append_market_bars_to_case_archive(
                _archive(), (_bar(currency="EUR"),), price_basis="raw_close"
            )


if __name__ == "__main__":
    unittest.main()
