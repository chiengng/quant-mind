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
threshold. Company and currency must align.

By default, the market-price observation and valuation must share the same
information cutoff. To compare a later quote with a historical valuation, pass
`allow_subsequent_market_price=True`. The output keeps `as_of` as the
valuation's information cutoff and records the quote's separate
`market_price_as_of` timestamp. A quote earlier than the valuation cutoff is
rejected. This explicit opt-in supports a current-price comparison without
silently changing the historical information set or introducing look-ahead
data into the valuation itself. The new timestamp is optional when reading
older serialized analyses.

This is not a buy/sell recommendation. The comparison does not account for
portfolio constraints, liquidity, taxes, execution, future changes, scenario
probabilities or qualitative business risks. Unresolved filing conflicts and
the assumptions behind the valuation must be reviewed separately.


The required margin-of-safety assumption is a dimensionless ratio. Its unit
must be `ratio`, `dimensionless` or `1`; a monetary unit is rejected both when
building the analysis and when validating a deserialized result.

See the runnable [subsequent-price comparison example](../examples/knowledge/greenwald_margin_of_safety.py).
