# Greenwald normalized-accounting to EPV bridge

The `build_greenwald_earnings_power_bridge` function connects one selected
`GreenwaldNormalizedMetric` to the existing deterministic
`EarningsPowerValuation` calculation.

The caller must select the metric by exact name and period and supply five
additional inputs: normalized tax rate, after-tax maintenance capex,
capitalization rate, net debt, and diluted shares. Each input must bind to an
analyst assumption already attached to the normalization, and the assumption's
numeric value must exactly match the calculation input.

The returned bridge preserves the selected metric's period and unit, all
evidence references used by the metric and its adjustments, all bound
assumption names, and unresolved SEC comparison IDs. It copies the
normalization's information cutoff and source into the EPV calculation.

This is a deterministic calculation adapter, not an accounting policy engine.
It does not select between conflicting SEC facts, infer maintenance capex,
decide whether an adjustment is economically justified, or resolve outstanding
comparisons. A missing or ambiguous metric and any missing/mismatched
assumption binding are rejected rather than guessed.
