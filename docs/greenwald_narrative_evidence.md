# SEC narrative evidence for Greenwald research

The SEC filing collectors retrieve primary documents and bounded accession
artifacts. `index_sec_filing_narratives` turns their extracted text into
source-linked sections that are easier to inspect during Greenwald-style
company research.

This is evidence organization, not valuation. It does not summarize away the
underlying source, infer whether a disclosure is economically important, or
calculate asset value, earnings power, growth or franchise value.

## Collect annual reports, current reports and proxy statements

Use the existing primary-document collector for a bounded mix of issuer filings:

```python
import asyncio
from datetime import date

from quantmind.configs import SecFilingDocumentsCfg
from quantmind.flows import collect_sec_filing_documents
from quantmind.preprocess import index_sec_filing_narratives

async def main():
    cfg = SecFilingDocumentsCfg(
        user_agent="QuantMind research contact@example.org",
        forms=("10-K", "10-K/A", "8-K", "8-K/A", "DEF 14A", "DEFA14A"),
        start_date=date(2023, 1, 1),
        max_documents=8,
    )
    documents = await collect_sec_filing_documents("AAPL", cfg=cfg)
    evidence = index_sec_filing_narratives(documents)
    for section in evidence.sections:
        print(
            section.form,
            section.filing_date,
            section.heading_path,
            section.topics,
            section.source_url,
            section.source_sha256,
        )
        print(section.text)

asyncio.run(main())
```

A runnable example is available at
[`examples/flows/sec_filing_narrative_index.py`](../examples/flows/sec_filing_narrative_index.py).

The collector uses the same explicit contact-bearing SEC User-Agent and
bounded document limits as the other EDGAR flows. The form selection can be
narrowed to annual reports or expanded to include other supported filing
types. For exhibits and supporting files, use
`collect_sec_filing_archive` and pass its result to the same index function.

## What is indexed

Each extracted section retains:

- Issuer CIK, filing accession, form, filing date and report date.
- Primary document or exhibit filename, content type and extraction status.
- Heading, heading hierarchy/path, section order and 1-based line range in
  the extracted text.
- The complete extracted section text, without an AI-generated summary.
- Original SEC source URL and SHA-256 hash of the downloaded source bytes.
- Broad multi-label discovery topics and the matched keyword fragments.

The section parser recognizes Markdown headings, SEC Item and Part headings,
and common proxy headings such as corporate governance, executive
compensation, beneficial ownership and related-person transactions. If no
headings are found, the complete document is retained as a single
`Document text` section. Text between recognized headings remains attached
to a section; the index does not discard unclassified text.

## Research topics

Topics help locate information relevant to Greenwald's research process:

| Topic | Example evidence |
|---|---|
| Business and competition | Business model, products, services, pricing, competitors and distribution. |
| Market and industry | Industry structure, cyclicality, market share and market conditions. |
| Operations and assets | Plants, production capacity, inventory, PP&E, goodwill and intangible assets. |
| Segments and customers | Operating/geographic segments, customer concentration, backlog and contract obligations. |
| Strategy and growth | Expansion, product launches, acquisitions, innovation and strategic initiatives. |
| Operating performance | MD&A, margins, operating trends, restructuring and unusual expenses. |
| Capital allocation and reinvestment | Capital expenditure, R&D, acquisitions, dividends and repurchases. |
| Debt and liquidity | Debt maturities, credit facilities, covenants, working capital and liquidity. |
| Risk and contingencies | Risk factors, commitments, guarantees, cybersecurity and off-balance-sheet matters. |
| Legal and regulatory | Litigation, legal proceedings, regulation and settlements. |
| Management and governance | Board composition, independence, oversight, succession and related-party transactions. |
| Executive compensation | Incentive plans, options, performance shares, bonuses and say-on-pay. |
| Ownership and related parties | Beneficial ownership, voting power and principal shareholders. |
| Environment and safety | Environmental exposures, climate, emissions and occupational or product safety. |
| Material events and disclosures | Current-report events, material agreements, leadership changes, mergers and dispositions. |

A section can have multiple topics. The returned matched terms make each
classification inspectable. Unclassified sections are retained. The labels
are search hints based on heading and section text, not canonical accounting
categories or judgments about the quality of a business.

## Provenance and completeness

`line_start` and `line_end` refer to the extracted text representation,
not the original EDGAR HTML line numbers or PDF page numbers. Use the
accession, filename and source URL to open the original filing or exhibit.
The SHA-256 hash identifies the exact downloaded bytes that were parsed.

When indexing an archive collection, only readable extracted artifacts with
a source record are included. Binary-only, failed and unavailable artifacts
are surfaced in warnings or remain visible through the original archive
collection. The full-submission wrapper text file is not duplicated as a
narrative exhibit. ZIP bundles containing XBRL payloads are not expanded
again by this narrative index; use the existing XBRL-specific collectors.

HTML and text extracts are best-effort representations. PDF extraction is
text-based and does not apply OCR to scanned pages. Tables may be represented
as extracted text rather than a fully structured table. Always review the
original document for layout-dependent disclosures, footnotes, tables,
graphics or missing content. Review collection and index warnings before
treating the narrative evidence as complete.

## What SEC narrative evidence does not establish

Filings can disclose how management describes strategy, competitive
conditions, assets, customers, risks, capital allocation and governance.
They do not independently establish replacement cost, liquidation recovery,
market share, customer retention, pricing power, sustainable maintenance
capital expenditure or management quality. These remain research questions
requiring corroboration from other sources and analyst judgment.
