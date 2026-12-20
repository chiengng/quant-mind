"""Collect a bounded sample of SEC sources and build one unified evidence index."""

import asyncio
from datetime import date

from quantmind.configs import (
    SecFinancialsCfg,
    SecFinancialStatementNotesCfg,
    SecInlineXbrlCfg,
    SecXbrlInstanceCfg,
)
from quantmind.flows import (
    collect_sec_financial_statement_notes,
    collect_sec_financials,
    collect_sec_inline_xbrl,
    collect_sec_xbrl_instances,
)
from quantmind.preprocess import (
    index_sec_financial_evidence,
    index_sec_financial_statement_notes,
)


async def main() -> None:
    """Collect a bounded issuer sample and display unified evidence."""
    user_agent = "QuantMind research contact@example.org"
    company_facts = await collect_sec_financials(
        "AAPL", cfg=SecFinancialsCfg(user_agent=user_agent)
    )
    notes_collection = await collect_sec_financial_statement_notes(
        "AAPL",
        cfg=SecFinancialStatementNotesCfg(
            user_agent=user_agent,
            dataset_urls=(
                "https://www.sec.gov/files/dera/data/"
                "financial-statement-notes-data-sets/2026_11_notes.zip",
            ),
            start_date=date(2020, 1, 1),
        ),
    )
    notes = index_sec_financial_statement_notes(notes_collection)
    inline = await collect_sec_inline_xbrl(
        "AAPL", cfg=SecInlineXbrlCfg(user_agent=user_agent, max_documents=3)
    )
    native = await collect_sec_xbrl_instances(
        "AAPL", cfg=SecXbrlInstanceCfg(user_agent=user_agent, max_documents=3)
    )
    dossier = index_sec_financial_evidence(
        company_facts=company_facts,
        financial_statement_notes=notes,
        inline_xbrl=inline,
        native_xbrl=native,
    )
    print(dossier.source_counts)
    for record in dossier.evidence[:20]:
        print(
            record.source_kind,
            record.accession_number,
            record.concept,
            record.raw_value,
            record.source.url if record.source else "source unavailable",
        )


if __name__ == "__main__":
    asyncio.run(main())
