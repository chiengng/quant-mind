# SEC Greenwald asset and claims table value candidates

`extract_sec_greenwald_asset_claim_table_values` creates unaggregated cell
candidates from asset/claims tables already discovered by
`discover_sec_greenwald_asset_claim_tables`.

- Retains original table, row and cell objects, row labels, column headers,
  source lines, footnote references and source provenance.
- Parses only standalone numeric tokens, including comma-grouped amounts and
  parenthesized negatives.
- Retains raw cell text when numeric parsing is ambiguous.
- Copies explicit period and unit signals from column headers and cell text.

No scale or currency conversion, period inference, aggregation, asset haircut,
fair-value estimate, liability netting or claim-priority conclusion is made.
Missing headers and cells remain unknown, not zero.
