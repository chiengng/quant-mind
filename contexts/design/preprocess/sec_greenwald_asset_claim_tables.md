# SEC Greenwald asset and claims table candidates

`discover_sec_greenwald_asset_claim_tables` scans an existing
`SecFilingTableIndex` for likely footnote tables relevant to asset quality,
liability completeness and claims review.

## Discovery dimensions

- Receivables quality and allowance disclosures.
- Inventory composition, write-downs and obsolescence.
- PP&E, depreciation and capital expenditure tables.
- Goodwill, intangible assets and impairment.
- Lease liabilities and maturity tables.
- Debt maturities and borrowings.
- Pension and postretirement obligations.
- Commitments, contingencies and legal proceedings.
- Deferred tax assets/liabilities and valuation allowances.
- Noncontrolling interests and preferred stock.

## Provenance and limitations

Every candidate retains its original `SecFilingTableEvidence`, including
accession, filing/report dates, source URL/hash/retrieval time, source record,
row/cell order, locators and footnote references. Multiple dimensions may be
reported for one table.

Matches are discovery leads, not evidence of fair value, recoverability,
complete liabilities, legal priority or settlement value. The module does not
parse or aggregate balances, apply haircuts, net assets and liabilities, or
make accounting judgements. No matching table means unknown coverage, not
evidence that the filing lacks the disclosure.
