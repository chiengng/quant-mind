"""Fetch and normalize a bounded Yahoo daily-price history.

Install the optional client with: pip install "yfinance>=0.2.65,<2"
Run manually; this example makes live Yahoo requests.
"""

import argparse
from datetime import date

from quantmind.flows.greenwald_market_data import (
    market_bar_to_greenwald_observation,
)
from quantmind.preprocess.greenwald_market_data import (
    YahooFinanceMarketDataClient,
)


def main() -> None:
    """Fetch and print explicitly requested Yahoo daily market prices."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--symbol", required=True)
    parser.add_argument("--company", required=True)
    parser.add_argument("--start", type=date.fromisoformat, required=True)
    parser.add_argument("--end", type=date.fromisoformat, required=True)
    parser.add_argument(
        "--price-basis",
        choices=("raw_close", "adjusted_close"),
        default="raw_close",
    )
    args = parser.parse_args()

    bars = YahooFinanceMarketDataClient().history(
        args.symbol,
        start=args.start,
        end=args.end,
    )
    for bar in bars:
        observation = market_bar_to_greenwald_observation(
            bar,
            company=args.company,
            price_basis=args.price_basis,
        )
        print(observation.model_dump_json())


if __name__ == "__main__":
    main()
