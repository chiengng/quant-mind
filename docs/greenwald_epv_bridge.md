# Greenwald normalized-accounting to EPV bridge

The `build_greenwald_earnings_power_bridge` function connects one selected
`GreenwaldNormalizedMetric` to the existing deterministic
`EarningsPowerValuation` calculation.

The caller must select the metric by exact name and period and supply five
additional inputs: normalized tax rate, after-tax maintenance capex,
capitalization rate, net debt, and diluted shares. Each input must bind to an
analyst assumption already attached to the normalization, and the assumption's
numeric value must exactly match the calculation input.

The returned bridge retains the selected `GreenwaldNormalizedMetric` as well
as the calculation result. This preserves the mapping from the reported metric
to its own evidence IDs, and from each signed adjustment to its evidence IDs
and analyst-assumption names. It also retains the mapping from each of the five
EPV calculation inputs to the exact analyst-assumption name bound to it; the
aggregate assumption-name list remains available for convenient lookup. The
bridge validates that these retained lineages agree with the nested EPV
calculation. It also retains unresolved SEC comparison IDs and copies the
normalization's information cutoff and source into the EPV calculation. Both
new lineage fields are optional when reading older serialized bridges.

This is a deterministic calculation adapter, not an accounting policy engine.
It does not select between conflicting SEC facts, infer maintenance capex,
decide whether an adjustment is economically justified, or resolve outstanding
comparisons. A missing or ambiguous metric and any missing/mismatched
assumption binding are rejected rather than guessed. See the runnable
[EPV bridge example](../examples/knowledge/greenwald_epv_bridge.py).
