# SEC Greenwald asset and claims table candidates

## Quick Summary

- **Purpose**: Identify source-preserving SEC tables that may support Greenwald asset-quality and liability/claims review.
- **Read when**: Reviewing receivables, inventory, PP&E, goodwill, leases, debt, pensions, contingencies or tax-related evidence.
- **Load next**: Read the [filing table index design](sec_filing_tables.md), [valuation input design](sec_greenwald_valuation_inputs.md), and [public Greenwald guide](../../../docs/greenwald_sec_readiness.md).
- **Status**: Implemented as a pure table-discovery pass. It makes no SEC requests and does not perform accounting judgements.

## Contents

- [Discovery dimensions](#discovery-dimensions)
- [Provenance and limitations](#provenance-and-limitations)
- [Validation](#validation)
- [Footnote index retention](#footnote-index-retention)

## Discovery dimensions

`discover_sec_greenwald_asset_claim_tables` scans an existing
`SecFilingTableIndex` for likely footnote tables relevant to asset quality,
liability completeness and claims review.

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

## Validation

Offline tests cover multiple dimensions per table, provenance retention,
truncation warnings, empty table indexes and no-match unknown coverage.


## Footnote index retention

The asset/claims table review carries the filing table index's original footnote evidence alongside table candidates. This preserves the accession-scoped footnote definitions for downstream cell-reference resolution without rewriting or interpreting their text.
