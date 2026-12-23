# SEC Greenwald research inputs

QuantMind's SEC collection work is intended to provide the source evidence used
by Greenwald-style research. This page describes what information is available
and how to retrieve it. It does not prescribe or calculate valuations.

## Financial statement and note evidence

Use `collect_sec_financial_statement_notes` to retrieve issuer-filtered
SEC Financial Statement and Notes archives. It preserves the as-filed SUB,
NUM, TXT, TAG, DIM, REN, PRE and CAL tables. Use
`index_sec_financial_statement_notes` to join numeric and text observations
to their filing, taxonomy label, concept description, unit, period, dimensions
and archive hash.

The resulting index is source-faithful:

- Numeric and text values remain strings exactly as delivered by the SEC.
- Custom-taxonomy flag, taxonomy tag/version and concept description remain
  available for every record with a matching TAG row.
- Dimensional values are joined from DIM by the SEC dimension hash.
- Filing form, filing date, reporting period, fiscal year and fiscal period are
  attached from SUB.
- Duplicate or alternative observations are preserved. No amendment,
  restatement, dimensional context or duplicate value is silently collapsed.
- SEC archive URL and SHA-256 are retained on each evidence record.

Topic labels are broad discovery hints matched against the taxonomy tag,
label and description. They help locate likely evidence for assets, liabilities,
earnings adjustments, cash generation and reinvestment, segments and growth,
management and ownership, and risks or commitments. They are not accounting
classifications, conclusions or valuation inputs. Unmatched facts remain in
the index with no topic tags, so heuristic coverage does not discard source
information.

## Example

```python
import asyncio
from datetime import date

from quantmind.configs import SecFinancialStatementNotesCfg
from quantmind.flows import collect_sec_financial_statement_notes
from quantmind.preprocess import index_sec_financial_statement_notes

async def main():
    cfg = SecFinancialStatementNotesCfg(
        user_agent="QuantMind research contact@example.org",
        dataset_urls=(
            "https://www.sec.gov/files/dera/data/"
            "financial-statement-notes-data-sets/2026_11_notes.zip",
        ),
        start_date=date(2020, 1, 1),
    )
    collected = await collect_sec_financial_statement_notes("AAPL", cfg=cfg)
    evidence = index_sec_financial_statement_notes(collected)
    for topic, count in evidence.topic_counts:
        print(topic, count)
    for item in evidence.facts:
        print(
            item.filing_date,
            item.form,
            item.tag,
            item.concept_label,
            item.raw_value,
            item.dimension_segments,
        )

asyncio.run(main())
```

A runnable version is in
[`examples/flows/sec_financial_statement_research_inputs.py`](../examples/flows/sec_financial_statement_research_inputs.py).

## What the evidence can support

| Greenwald research question | SEC evidence to retrieve |
|---|---|
| What assets are on the balance sheet? | NUM and TXT facts for cash, receivables, inventories, PP&E, goodwill, intangibles, investments, leases and other tagged assets. |
| What claims rank ahead of equity? | Debt, lease liabilities, accounts payable, accruals, pension obligations, deferred taxes, commitments and contingency disclosures. |
| What earnings are sustainable? | Revenue, costs, operating earnings, depreciation, amortization, impairments, restructuring, stock compensation, tax disclosures and footnotes. |
| How much reinvestment is required? | Capital expenditures, PP&E additions, software, R&D, acquisitions, depreciation and segment-level capital expenditures where reported. |
| Where does growth or franchise evidence appear? | Operating and geographic segment facts, customer and product disclosures, backlog and remaining performance obligations where tagged. |
| What affects risk and capital allocation? | Litigation, guarantees, covenants, environmental and pension disclosures, dividends, repurchases, debt issuance and repayments. |

SEC taxonomy tags are not consistent proxies for economic concepts across
companies. The raw TAG, DIM, PRE, CAL and TXT evidence must be inspected,
especially for custom tags and issuer-specific dimensions. Topic matching is
intentionally conservative and should be expanded through tests when new
taxonomy terms are encountered.

## Information not established by SEC filings alone

The data sources can disclose recorded asset values, capital expenditures,
operating segments, expenses, contracts and commitments. They do not establish
current asset replacement cost, liquidation recovery value, normalized
maintenance capital expenditure, sustainable margins, competitive advantage,
market share, customer retention, or the value of management. These require
additional company research, industry sources, market data and explicit
analyst judgments.

## Collection completeness

The output is bounded by the selected SEC archive periods, filing forms,
filing-date range, download-size limit, ZIP-size limit and selected-row limits.
Inspect all collection and index warnings. For full context or a value whose
precision or tags matter, use the underlying filing and existing Inline XBRL
or native XBRL collectors as well. This index is a navigation layer over SEC
evidence, not a lossless reconstruction of the original report.
