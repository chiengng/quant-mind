"""Collect SEC filings and build a source-linked narrative evidence index."""

import asyncio
from datetime import date

from quantmind.configs import SecFilingDocumentsCfg
from quantmind.flows import collect_sec_filing_documents
from quantmind.preprocess import index_sec_filing_narratives


async def main() -> None:
    """Collect a bounded mix of annual, current and proxy filing documents."""
    cfg = SecFilingDocumentsCfg(
        user_agent="QuantMind research contact@example.org",
        forms=("10-K", "10-K/A", "8-K", "8-K/A", "DEF 14A", "DEFA14A"),
        start_date=date(2023, 1, 1),
        max_documents=8,
        max_document_bytes=30_000_000,
    )
    collected = await collect_sec_filing_documents("AAPL", cfg=cfg)
    evidence = index_sec_filing_narratives(collected)

    print(
        f"{evidence.issuer_name}: {evidence.source_document_count} documents, "
        f"{len(evidence.sections)} sections"
    )
    for topic, count in evidence.topic_counts:
        print(f"{topic}: {count}")
    for section in evidence.sections:
        if not section.topics:
            continue
        print(
            section.form,
            section.filing_date,
            section.filename,
            section.heading_path,
            section.topics,
            section.source_url,
            section.source_sha256,
        )
        print(section.text[:1_000])
    for warning in evidence.warnings:
        print("WARNING:", warning)


if __name__ == "__main__":
    asyncio.run(main())
