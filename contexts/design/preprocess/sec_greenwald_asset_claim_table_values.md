# SEC Greenwald asset and claims table value candidates

## Quick Summary

- **Purpose**: Extract source-preserving numeric cell candidates from asset and claims footnote tables.
- **Read when**: Reviewing debt maturities, lease commitments, pension obligations, receivables quality, inventory composition or other balance-sheet notes.
- **Load next**: Read the [asset/claims table discovery design](sec_greenwald_asset_claim_tables.md), [filing table index design](sec_filing_tables.md), and [Greenwald review bundle design](sec_greenwald_review_bundle.md).
- **Status**: Implemented as a pure offline extraction pass; no SEC requests or accounting judgements are performed.

## Contents

- [Candidate construction](#candidate-construction)
- [Limitations](#limitations)
- [Validation](#validation)
- [Footnote resolution](#footnote-resolution)
- [Unresolved footnote references](#unresolved-footnote-references)

## Candidate construction

`extract_sec_greenwald_asset_claim_table_values` creates unaggregated cell
candidates from asset/claims tables already discovered by
`discover_sec_greenwald_asset_claim_tables`.

- Retains original table, row and cell objects, row labels, column headers,
  source lines, footnote references and source provenance.
- Parses only standalone numeric tokens, including comma-grouped amounts and
  parenthesized negatives.
- Retains raw cell text when numeric parsing is ambiguous.
- Copies explicit period and unit signals from column headers and cell text.

## Limitations

No scale or currency conversion, period inference, aggregation, asset haircut,
fair-value estimate, liability netting or claim-priority conclusion is made.
Missing headers and cells remain unknown, not zero.

## Validation

Offline tests cover explicit unit/period context, raw source cell retention,
footnote references, ambiguous numeric text and unknown coverage when no
asset/claims tables are available.


### Table caption and summary context

Asset/claims cell candidates retain the table caption and summary separately from column-header context. Explicit period and unit signals may be read from either table-level context or the column header, while report dates are not substituted for missing periods and no scale or currency conversion is applied.


## Footnote resolution

Each value candidate carries footnote evidence whose exact footnote ID appears in the cell's original references and whose accession matches the table's filing. Other reference IDs remain untouched on the original cell; footnotes from other accessions are never attached. Footnote text is linked as source evidence only and is not interpreted.


## Unresolved footnote references

Each value candidate separately lists reference IDs that were present on its source cell but did not resolve to a footnote definition within the same filing accession. These are explicit extraction/linkage warnings, not evidence that the underlying disclosure is absent. The raw cell references remain preserved and reviewers should inspect the original filing.
