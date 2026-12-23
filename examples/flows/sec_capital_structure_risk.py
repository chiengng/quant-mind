"""Discover and inspect SEC capital-structure and risk evidence leads."""

import asyncio
from datetime import date

from quantmind.configs import SecFilingDocumentsCfg
from quantmind.flows import collect_sec_filing_documents
from quantmind.preprocess import (
    index_sec_capital_structure_risk,
    index_sec_filing_narratives,
)


async def main() -> None:
    """Index a bounded set of filing sections into inspectable research leads."""
    documents = await collect_sec_filing_documents(
        "AAPL",
        cfg=SecFilingDocumentsCfg(
            user_agent="QuantMind research contact@example.org",
            forms=("10-K", "10-K/A", "10-Q", "10-Q/A", "8-K", "8-K/A"),
            start_date=date(2022, 1, 1),
            max_documents=12,
        ),
    )
    narratives = index_sec_filing_narratives(documents)

    # Pass a Phase 21 SecUnifiedFinancialEvidenceIndex as financial_evidence
    # when the existing financial collectors have produced one.
    risk = index_sec_capital_structure_risk(filing_narratives=narratives)
    for lead in risk.leads:
        print(
            lead.category,
            lead.form,
            lead.accession_number,
            lead.concept_or_heading,
            lead.matched_terms,
            lead.source_url,
            lead.section_id,
        )


if __name__ == "__main__":
    asyncio.run(main())
