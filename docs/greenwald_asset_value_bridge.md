# Greenwald asset-value bridge

`build_greenwald_asset_value_bridge` converts explicit asset marks into the
existing liquidation or reproduction NAV model while preserving source
lineage.

Asset names must be unique within a valuation so duplicate line items cannot
silently inflate net asset value. Every asset input cites attached evidence.
When an asset's adjusted value
differs from its reported value, the adjustment must have a rationale and bind
to an attached numeric analyst assumption. The assumption's signed value must
equal the difference between adjusted and reported values and its unit must
match the bridge unit. Total liabilities and diluted shares must each cite
attached evidence; nonzero preferred claims must also cite evidence.

The bridge carries all referenced evidence IDs, adjustment assumption names,
and unresolved comparison IDs. It does not estimate asset haircuts, replacement
costs, business viability, liabilities, or share counts. Those remain explicit
inputs requiring analyst judgment and evidence. A missing source or mismatched
assumption is rejected rather than inferred.
