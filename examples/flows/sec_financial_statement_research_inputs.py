"""Collect SEC notes and build a searchable Greenwald input evidence index."""

import asyncio
from datetime import date

from quantmind.configs import SecFinancialStatementNotesCfg
from quantmind.flows import collect_sec_financial_statement_notes
from quantmind.preprocess import index_sec_financial_statement_notes


async def main() -> None:
    """Collect a bounded filing history and show evidence by research topic."""
    cfg = SecFinancialStatementNotesCfg(
        user_agent="QuantMind research contact@example.org",
        dataset_urls=(
            "https://www.sec.gov/files/dera/data/"
            "financial-statement-notes-data-sets/2026_11_notes.zip",
        ),
        forms=("10-K", "10-K/A", "10-Q", "10-Q/A"),
        start_date=date(2020, 1, 1),
        max_dataset_bytes=800_000_000,
        max_rows_per_table=250_000,
    )
    collected = await collect_sec_financial_statement_notes("AAPL", cfg=cfg)
    index = index_sec_financial_statement_notes(collected)

    print(
        f"{index.issuer_name}: {len(index.facts)} indexed numeric/text records"
    )
    for topic, count in index.topic_counts:
        print(f"{topic}: {count}")
    for fact in index.facts:
        if not fact.topics:
            continue
        print(
            fact.form,
            fact.filing_date,
            fact.table_name,
            fact.tag,
            fact.concept_label,
            fact.raw_value,
            fact.unit,
            fact.dimension_segments,
            fact.topics,
            fact.source_sha256,
        )
    for warning in index.warnings:
        print("WARNING:", warning)


if __name__ == "__main__":
    asyncio.run(main())
