# Greenwald margin-of-safety comparison

`build_greenwald_margin_of_safety_analysis` compares a dated market-price
observation with one explicitly selected per-share valuation reference:
reproduction value or earnings-power value.

The market price is a separate evidence observation with its own source,
currency, timestamp and evidence ID. The required margin of safety is a sourced `GreenwaldAnalystAssumption`
with an explicit numeric value, rationale, source and information cutoff. Its
value must match the requested margin and its cutoff must match the valuation.
The complete assumption record is retained in the output.

The output includes the reference value, maximum entry price under the
specified margin, implied discount and a mechanical threshold status. A
non-positive reference value produces `not_assessed`, not a fabricated
threshold. Company, currency and information cutoffs must align.

This is not a buy/sell recommendation. The comparison does not account for
portfolio constraints, liquidity, taxes, execution, future changes, scenario
probabilities or qualitative business risks. Unresolved filing conflicts and
the assumptions behind the valuation must be reviewed separately.


The required margin-of-safety assumption is a dimensionless ratio. Its unit
must be `ratio`, `dimensionless` or `1`; a monetary unit is rejected both when
building the analysis and when validating a deserialized result.
