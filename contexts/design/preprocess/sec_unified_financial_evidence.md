# Unified SEC financial evidence index

## Quick Summary

- **Purpose**: Connect Company Facts, Financial Statement and Notes, Inline XBRL and native XBRL observations into one issuer-level evidence navigation model.
- **Read when**: Researching as-filed assets, liabilities, earnings, reinvestment, segments, ownership-related compensation, commitments or risk evidence.
- **Load next**: Read [the user guide](../../../docs/greenwald_unified_financial_evidence.md) and implementation in `quantmind/preprocess/sec_unified_financial_evidence.py`.
- **Status**: Implemented as a pure index over existing collector results; no new network path or calculation engine.

## Design

The input collections are already parsed and bounded. The index enforces one issuer CIK across supplied inputs, propagates collection/parser warnings, and creates a common navigation record for every input observation.

Every record retains its typed source object. Inline and native XBRL records additionally retain their resolved typed context and unit. This keeps parser-specific information available rather than flattening it irreversibly into common columns.

## Non-goals

- No cross-source deduplication or winner selection.
- No restatement/amendment precedence rules.
- No unit conversion, period inference or canonical accounting classification.
- No asset valuation, earnings normalization, growth or franchise calculations.
- No guarantee that the selected source collections cover all filings or disclosures.

Company Facts stores parsed Decimal observations and does not preserve original JSON number formatting. Financial Statement and Notes keeps raw TSV lexical values. Inline and native XBRL keep raw value text and richer context/source objects. Review each source's warnings and coverage before interpreting the evidence.
