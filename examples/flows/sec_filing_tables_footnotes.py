"""Index addressable tables and footnotes from SEC filing archives."""

import asyncio
from datetime import date

from quantmind.configs import SecFilingArchiveCfg
from quantmind.flows import collect_sec_filing_archive
from quantmind.preprocess import index_sec_filing_tables


async def main() -> None:
    """Collect a bounded filing archive set and index its tables."""
    archives = await collect_sec_filing_archive(
        "AAPL",
        cfg=SecFilingArchiveCfg(
            user_agent="QuantMind research contact@example.org",
            forms=("10-K", "10-K/A", "10-Q", "10-Q/A"),
            start_date=date(2022, 1, 1),
            max_documents=4,
            max_artifacts=250,
            retain_raw_content=True,
        ),
    )
    index = index_sec_filing_tables(filing_archive=archives)
    print("tables:", index.table_count, "footnotes:", index.footnote_count)
    for table in index.tables:
        print(
            table.accession_number,
            table.filename,
            table.element_id,
            table.caption,
            table.source_line_start,
            table.row_count,
        )


if __name__ == "__main__":
    asyncio.run(main())
