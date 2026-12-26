"""Fetch and normalize a bounded Yahoo daily-price history.

Install with: pip install -e ".[market-data]"
Run manually; this example makes live Yahoo requests.
"""

from datetime import date

from quantmind.flows.greenwald_market_data import (
    market_bar_to_greenwald_observation,
)
from quantmind.preprocess.greenwald_market_data import (
    YahooFinanceMarketDataClient,
)


def main() -> None:
    client = YahooFinanceMarketDataClient()
    bars = client.history(
        "AAPL",
        start=date(2025, 1, 2),
        end=date(2025, 1, 10),
    )
    for bar in bars:
        observation = market_bar_to_greenwald_observation(
            bar,
            company="Apple Inc.",
            price_basis="raw_close",
        )
        print(observation.model_dump_json())


if __name__ == "__main__":
    main()
