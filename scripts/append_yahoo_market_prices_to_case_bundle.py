"""Append explicitly requested Yahoo prices to a verified Greenwald case bundle."""

from __future__ import annotations

import argparse
from datetime import date
from pathlib import Path
from typing import Sequence

from quantmind.flows.greenwald_market_data import (
    append_market_bars_to_case_archive,
)
from quantmind.knowledge.greenwald_case_bundle import (
    export_greenwald_case_bundle,
    load_greenwald_case_bundle_archive,
)
from quantmind.preprocess.greenwald_market_data import (
    MarketDataError,
    YahooFinanceMarketDataClient,
)


def main(argv: Sequence[str] | None = None) -> int:
    """Fetch bounded Yahoo history and atomically write an updated case bundle."""
    parser = argparse.ArgumentParser(
        description=(
            "Append Yahoo daily prices to a verified Greenwald case bundle. "
            "The caller must explicitly confirm the issuer/symbol mapping."
        )
    )
    parser.add_argument("--input", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--expected-case-sha256")
    parser.add_argument("--issuer-name", required=True)
    parser.add_argument("--symbol", required=True)
    parser.add_argument("--start", required=True, type=date.fromisoformat)
    parser.add_argument("--end", required=True, type=date.fromisoformat)
    parser.add_argument(
        "--price-basis",
        choices=("raw_close", "adjusted_close"),
        default="raw_close",
    )
    args = parser.parse_args(argv)

    try:
        archive = load_greenwald_case_bundle_archive(
            args.input,
            expected_case_sha256=args.expected_case_sha256,
        )
        if (
            args.issuer_name.strip().casefold()
            != archive.case.issuer_name.casefold()
        ):
            raise ValueError(
                "--issuer-name must exactly match the issuer in the case bundle"
            )
        bars = YahooFinanceMarketDataClient().history(
            args.symbol,
            start=args.start,
            end=args.end,
        )
        updated = append_market_bars_to_case_archive(
            archive,
            bars,
            price_basis=args.price_basis,
        )
        exported = export_greenwald_case_bundle(
            updated.case,
            args.output,
            artifacts=updated.artifacts,
        )
    except (MarketDataError, OSError, ValueError) as error:
        parser.error(str(error))

    added = len(exported.case.market_observations) - len(
        archive.case.market_observations
    )
    print(
        f"Appended {added} market observations; "
        f"case SHA-256: {exported.case_sha256}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
