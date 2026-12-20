# Index SEC capital-structure and risk evidence

## Quick Summary

- **Purpose**: Surface source-linked research leads about debt, leases, pensions, claims, dilution, contingencies, covenants, liquidity and audit/control matters.
- **Read when**: Reviewing Greenwald's balance-sheet claims, potential obligations, financial structure and permanent-impairment risks.
- **Load next**: Read the [capital-structure and risk evidence guide](../../../docs/greenwald_capital_structure_risk.md) and implementation in `quantmind/preprocess/sec_capital_structure_risk.py`.
- **Status**: Implemented as a pure discovery layer over Phase 21 unified financial evidence and Phase 18 filing narrative sections.

## Contents

- [Input evidence](#input-evidence)
- [Category matching](#category-matching)
- [Provenance and source navigation](#provenance-and-source-navigation)
- [Boundaries](#boundaries)

## Input evidence

The index accepts one or both already-built issuer-level results: `SecUnifiedFinancialEvidenceIndex` and `SecFilingNarrativeIndex`. If both are supplied, their CIKs must match. It performs no network access and propagates the warnings from each input.

## Category matching

Each source observation is searched against nine inspectable category term groups: debt maturities, leases, pension/post-employment benefits, preferred/convertible claims, equity dilution, guarantees/contingencies, covenants/restrictions, liquidity/credit and audit/internal-control matters. Matches are multi-label and matched terms are returned with each lead.

## Provenance and source navigation

Each lead retains its typed source record. Filing accession, form, dates, source URL, SHA-256, retrieval time and filename are included where available. Narrative leads also retain section IDs and line ranges. Financial facts retain their source value and unit; the matcher does not inspect the numeric value.

## Boundaries

These are discovery hints, not accounting conclusions, liability recognition, materiality assessments or risk rankings. A missing match does not establish the absence of an obligation or exposure. The index performs no numeric aggregation, debt-maturity calculation, share dilution calculation, probability assessment or valuation adjustment.
