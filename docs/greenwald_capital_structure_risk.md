# SEC capital-structure and risk evidence

This guide describes a source-linked discovery layer over the existing unified
financial evidence index and filing narrative index. It does not download
additional SEC data.

## Discover capital-structure and risk disclosures

`index_sec_capital_structure_risk` accepts one or both existing results:

- `SecUnifiedFinancialEvidenceIndex` for Company Facts, Financial Statement
  and Notes, Inline XBRL and native XBRL observations.
- `SecFilingNarrativeIndex` for extracted sections from primary filings and
  readable accession artifacts.

The inputs must refer to the same issuer CIK. Each input record is checked
against conservative keyword groups for debt maturities, leases, pensions and
post-employment benefits, preferred/convertible claims, equity dilution,
guarantees/contingencies, covenants/restrictions, liquidity/credit, and audit
or internal-control matters. Matching is multi-label: one section or fact can
produce leads in several categories.

## Inspectable source leads

Every lead retains its source kind, issuer, accession, form, dates, matched
terms, and original typed source record. Where supplied by the source, it
includes the original SEC URL, SHA-256, retrieval time, raw source value/unit,
filename, and (for narratives) section ID and extracted-text line range.
Use `by_category`, `by_accession`, and `category_counts` to navigate the
result.

For a financial fact, the matcher searches the concept, label, taxonomy
description when present, and dimension labels. It does not search the numeric
value. For narrative evidence, it searches the heading path, heading and full
extracted section text. The matched keyword fragments are returned so users
can inspect why an item was surfaced.

## Interpret with care

A match is a retrieval lead, not a finding that a liability is recognized,
material, due, enforceable, senior, or economically significant. It does not
indicate whether an exposure is funded, insured, disputed, offset, contingent,
or already reflected in another item. The absence of a match is not evidence
that no such item exists: coverage is bounded by the filings, artifacts,
extractions and structured collections supplied to the index.

The index performs no amount conversion or aggregation, maturity schedule
calculation, dilution calculation, debt reconciliation, risk ranking,
probability assessment, materiality assessment, accounting classification or
valuation adjustment. Review the original filing, notes, XBRL contexts,
dimensions and source warnings before using a lead as research evidence.

## Example

```python
import asyncio
from datetime import date

from quantmind.configs import SecFilingDocumentsCfg
from quantmind.flows import collect_sec_filing_documents
from quantmind.preprocess import (
    index_sec_capital_structure_risk,
    index_sec_filing_narratives,
    index_sec_financial_evidence,
)

async def main():
    # Assume the four source collectors and Phase 21 index have already
    # produced the unified financial evidence index for this issuer.
    financial_evidence = ...  # SecUnifiedFinancialEvidenceIndex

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
    risk = index_sec_capital_structure_risk(
        financial_evidence=financial_evidence,
        filing_narratives=narratives,
    )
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

asyncio.run(main())
```

The example shows the existing narrative-document path; the unified financial
evidence index is the output of the existing Phase 21 collectors/indexer.
Inspect all collection and index warnings and tune the source limits to the
research question.
