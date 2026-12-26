"""Tests for the Yahoo-to-case-bundle append CLI."""

import unittest
from datetime import date
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from scripts.append_yahoo_market_prices_to_case_bundle import main


class AppendYahooMarketPricesCliTests(unittest.TestCase):
    def test_requires_matching_issuer_and_passes_explicit_request_scope(self):
        archive = SimpleNamespace(
            case=SimpleNamespace(
                issuer_name="Example Co",
                market_observations=(),
            ),
            artifacts=(),
        )
        updated = SimpleNamespace(
            case=SimpleNamespace(market_observations=(object(), object())),
            artifacts=(),
        )
        exported = SimpleNamespace(
            case=updated.case,
            case_sha256="b" * 64,
        )
        with (
            patch(
                "scripts.append_yahoo_market_prices_to_case_bundle."
                "load_greenwald_case_bundle_archive",
                return_value=archive,
            ),
            patch(
                "scripts.append_yahoo_market_prices_to_case_bundle."
                "YahooFinanceMarketDataClient"
            ) as client_type,
            patch(
                "scripts.append_yahoo_market_prices_to_case_bundle."
                "append_market_bars_to_case_archive",
                return_value=updated,
            ) as append,
            patch(
                "scripts.append_yahoo_market_prices_to_case_bundle."
                "export_greenwald_case_bundle",
                return_value=exported,
            ) as export,
            patch("builtins.print") as print_output,
        ):
            client_type.return_value.history.return_value = ("bar",)
            result = main(
                [
                    "--input",
                    "input.json",
                    "--output",
                    "output.json",
                    "--issuer-name",
                    "Example Co",
                    "--symbol",
                    "EXM",
                    "--start",
                    "2025-01-01",
                    "--end",
                    "2025-02-01",
                    "--price-basis",
                    "adjusted_close",
                ]
            )

        self.assertEqual(result, 0)
        client_type.return_value.history.assert_called_once_with(
            "EXM", start=date(2025, 1, 1), end=date(2025, 2, 1)
        )
        append.assert_called_once_with(
            archive, ("bar",), price_basis="adjusted_close"
        )
        export.assert_called_once_with(
            updated.case, Path("output.json"), artifacts=()
        )
        print_output.assert_called_once()

    def test_rejects_issuer_name_that_does_not_match_case(self):
        archive = SimpleNamespace(
            case=SimpleNamespace(issuer_name="Example Co")
        )
        with (
            patch(
                "scripts.append_yahoo_market_prices_to_case_bundle."
                "load_greenwald_case_bundle_archive",
                return_value=archive,
            ),
            patch(
                "scripts.append_yahoo_market_prices_to_case_bundle."
                "YahooFinanceMarketDataClient"
            ) as client_type,
            self.assertRaises(SystemExit) as raised,
        ):
            main(
                [
                    "--input",
                    "input.json",
                    "--output",
                    "output.json",
                    "--issuer-name",
                    "Other Co",
                    "--symbol",
                    "EXM",
                    "--start",
                    "2025-01-01",
                    "--end",
                    "2025-02-01",
                    "--price-basis",
                    "raw_close",
                ]
            )
        self.assertEqual(raised.exception.code, 2)
        client_type.assert_not_called()


if __name__ == "__main__":
    unittest.main()
