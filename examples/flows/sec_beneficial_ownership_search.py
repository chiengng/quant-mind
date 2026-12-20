"""Discover candidate SEC Schedule 13D/G filings across reporting persons."""

import asyncio
from datetime import date

from quantmind.configs import SecBeneficialOwnershipSearchCfg
from quantmind.flows import search_sec_beneficial_ownership


async def main() -> None:
    """Search a bounded date window for beneficial-ownership disclosures."""
    cfg = SecBeneficialOwnershipSearchCfg(
        user_agent="QuantMind research contact@example.org",
        query_terms=("AAPL", "0000320193"),
        start_date=date(2020, 1, 1),
        end_date=date(2026, 12, 20),
        max_pages_per_query=10,
        max_hits=1_000,
    )
    result = await search_sec_beneficial_ownership("AAPL", cfg=cfg)

    print(f"Searches: {result.queries}")
    print(f"Candidate documents: {len(result.hits)}")
    for hit in result.hits:
        print(
            hit.form,
            hit.filing_date,
            hit.filer_cik,
            hit.accession_number,
            hit.filename,
            hit.document_url,
            f"matched by: {hit.query}",
        )
    for warning in result.warnings:
        print("WARNING:", warning)


if __name__ == "__main__":
    asyncio.run(main())
