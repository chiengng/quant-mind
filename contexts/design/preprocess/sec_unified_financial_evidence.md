# Unified SEC financial evidence index

## Quick Summary

- **Purpose**: Connect Company Facts, Financial Statement and Notes, Inline XBRL and native XBRL observations into one issuer-level evidence navigation model.
- **Read when**: Researching as-filed assets, liabilities, earnings, reinvestment, segments, ownership-related compensation, commitments or risk evidence.
- **Load next**: Read [the user guide](../../../docs/greenwald_unified_financial_evidence.md) and implementation in `quantmind/preprocess/sec_unified_financial_evidence.py`.
- **Status**: Implemented as a pure index over existing collector results; no new network path or calculation engine.

## Contents

- [Input collections](#input-collections)
- [Unified evidence records](#unified-evidence-records)
- [Provenance and source preservation](#provenance-and-source-preservation)
- [Boundaries](#boundaries)
- [Non-goals](#non-goals)

## Input collections

The index accepts one or more already-collected issuer results: Company Facts, the Financial Statement and Notes research-input index, Inline XBRL, and native XBRL instance collections. It performs no network requests and requires the supplied collections to have the same issuer CIK.

## Unified evidence records

Each source observation receives a common locator for issuer, accession, form, dates, concept, value, unit, period, context and artifact. Access by exact accession or source family is supported.

## Provenance and source preservation

Original parsed records remain attached to every unified observation. Inline and native XBRL records also retain their resolved typed context and unit objects. Collection and parser warnings are propagated.

## Boundaries

The input collections are already parsed and bounded. The index enforces one issuer CIK across supplied inputs, propagates collection/parser warnings, and creates a common navigation record for every input observation.

Every record retains its typed source object. Inline and native XBRL records additionally retain their resolved typed context and unit. This keeps parser-specific information available rather than flattening it irreversibly into common columns.

## Non-goals

- No cross-source deduplication or winner selection.
- No restatement/amendment precedence rules.
- No unit conversion, period inference or canonical accounting classification.
- No asset valuation, earnings normalization, growth or franchise calculations.
- No guarantee that the selected source collections cover all filings or disclosures.

Company Facts stores parsed Decimal observations and does not preserve original JSON number formatting. Financial Statement and Notes keeps raw TSV lexical values. Inline and native XBRL keep raw value text and richer context/source objects. Review each source's warnings and coverage before interpreting the evidence.
