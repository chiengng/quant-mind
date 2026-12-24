# SEC Greenwald segment-table candidates

`discover_sec_greenwald_segment_tables` identifies likely business-segment and
business-mix tables from an existing `SecFilingTableIndex`.

## What it does

- Searches table captions, summaries and retained cell text for conservative
  segment, geography, product/service and major-customer signals.
- Emits a table-level review candidate and retains the complete original
  `SecFilingTableEvidence`, including accession, filing/report dates, source
  URL/hash/retrieval time, row/cell order, source locators and footnote refs.
- Preserves multiple signals when a table mentions more than one dimension.
- Flags extraction-truncated tables for inspection.

## What it does not do

Keyword matches are discovery leads, not proof of reportable segments. The
index does not parse numeric values, infer units or periods from table layout,
aggregate segment revenue, calculate margins, reconcile totals to consolidated
statements, or interpret business economics. Original table rows and cells
remain available for a later source-aware review stage.

No matching tables means unknown coverage, not evidence that segment
disclosures are absent. The source table index must already have been built
from collected filing artifacts or narrative sections; this operation makes
no network requests.


## Footnote retention

The segment-table review carries footnote definitions from the filing table index only for accessions represented by discovered segment-table candidates. Original footnote text and source locators remain intact; downstream cell-reference resolution must use the exact accession and reference ID.
