"""Collect public SEC filings and Company Facts for Apple."""

import asyncio
from datetime import date

from quantmind.configs.sec_edgar import SecFinancialsCfg
from quantmind.flows.sec_edgar import collect_sec_financials


async def main() -> None:
    """Run a bounded example collection for Apple's public filings."""
    cfg = SecFinancialsCfg(
        user_agent="QuantMind research contact@example.org",
        start_date=date(2020, 1, 1),
    )
    result = await collect_sec_financials("AAPL", cfg=cfg)
    print(
        f"{result.issuer.name}: {len(result.filings)} filings, "
        f"{len(result.facts)} facts"
    )
    for metric, fact in result.normalized[:20]:
        print(metric, fact.value, fact.unit, fact.end, fact.accession_number)


if __name__ == "__main__":
    asyncio.run(main())
