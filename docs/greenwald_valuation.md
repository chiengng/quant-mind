# Greenwald valuation primitives

This guide documents the first deterministic valuation contracts. They are
inputs-and-calculations, not automated appraisals or investment recommendations.

## Asset value

Use AssetValuation for one explicitly chosen basis: liquidation for a non-viable
business, or reproduction for a viable business. Business viability is recorded
separately so an uncertain classification is visible rather than silently
resolved. Every asset has both its reported amount and an adjusted amount. If
those amounts differ, a rationale is required.

Net asset value = sum(adjusted assets) - total liabilities - preferred claims.
Per-share value divides that amount by diluted shares. No recovery rates,
replacement costs, hidden asset categories, or liability estimates are inferred.

## Earnings Power Value

EarningsPowerValuation records reported operating earnings and signed,
individually explained adjustments. Its deterministic calculation is:

1. Normalized operating earnings = reported operating earnings + adjustments.
2. Normalized after-tax earnings = normalized operating earnings x (1 - tax rate).
3. Sustainable earnings = normalized after-tax earnings - after-tax maintenance capex.
4. Enterprise value = sustainable earnings / capitalization rate.
5. Equity value = enterprise value - net debt.
6. Per-share EPV = equity value / diluted shares.

The maintenance-capex field is explicitly after tax; this avoids silently
assuming a tax shield. The capitalization rate is a user-supplied no-growth
capitalization assumption. These models do not infer sustainable earnings,
maintenance capex, tax rates, or cost of capital from SEC data.

## Accounting normalization inputs

Use `GreenwaldAccountingNormalization` to preserve selected reported metrics separately from analyst adjustments. Each `GreenwaldNormalizedMetric` records its reported value, unit, period, evidence IDs and selection rationale; its normalized value is the reported value plus signed, explicitly sourced adjustments. Adjustments must cite attached SEC/dossier evidence, an attached analyst assumption, or both. Unresolved comparison IDs remain visible rather than being silently adjudicated. See the [accounting normalization design](../contexts/design/knowledge/greenwald_accounting.md).

This model does not choose authoritative facts, interpret taxonomy semantics, or decide whether an item is genuinely non-recurring. Those remain explicit research judgments.

## Criterion-level assessments

Use GreenwaldAssessment to record one criterion-level conclusion without collapsing the research into an aggregate score. The model keeps dossier evidence references, reproducible derived values, analyst assumptions, outstanding external research requirements, and limitations in separate typed fields. Every derived value must reference evidence IDs attached to the same assessment. An assessment marked supported or contradicted must cite evidence or a derived value. An external requirement marked provided must identify its supporting evidence IDs.

The assessment status is supported, contradicted, incomplete, or not_assessed. These are research states, not investment ratings. The model does not determine the status automatically or infer evidence quality from the number of references. See the [criterion-level assessment example](../examples/knowledge/greenwald_assessment.py) and the [validation architecture](../contexts/design/knowledge/greenwald_validation.md).

## Important boundaries

Asset value and EPV are separate valuation lenses and should not be added
together. Growth, franchise economics, competitive-advantage analysis, portfolio
construction, market prices, and margin-of-safety decisions are intentionally
outside this first phase. Facts and analyst assumptions should be separately
documented in the source and rationale fields.
