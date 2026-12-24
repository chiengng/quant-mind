# SEC Greenwald segment table value candidates

`extract_sec_greenwald_segment_table_values` creates unaggregated value
candidates from tables already identified by
`discover_sec_greenwald_segment_tables`.

## Candidate construction

- The first non-empty cell in each data row is retained as a row label.
- Every later non-empty cell is preserved as a candidate, including cells
  whose text cannot be parsed as a standalone number.
- Original row and cell objects are attached, preserving cell coordinates,
  source lines, element IDs, footnote references and truncation markers.
- Header text is attached by original column index. Recognized measure labels,
  period labels and unit signals are exposed separately as review hints.
- A Decimal value is emitted only for an unambiguous standalone numeric token,
  including simple comma grouping, currency symbols and parenthesized negatives.

## Deliberate limits

- No currency or scale conversion is performed; "USD millions" remains header
  context and the parsed Decimal is the literal displayed number.
- Period labels are copied from headers, not inferred from filing dates.
- No segment/member names are inferred from row labels.
- No row totals, segment totals, consolidated reconciliation, margins or
  growth rates are calculated.
- Unrecognized headers, units and periods remain unclassified; missing values
  remain unknown, not zero.
- Candidate order follows original filing table, row and cell order. No
  authoritative fact is selected.

The original `SecFilingTableEvidence` remains reachable from every candidate,
including accession, filing/report dates, source URL/hash/retrieval time,
source record, original rows and footnote references.


## Footnote resolution

Each value candidate carries footnote evidence only when an exact reference ID on its original cell matches a footnote in the same filing accession. Original references remain unchanged, footnotes from other filings are excluded, and footnote text remains unadjudicated source evidence.
