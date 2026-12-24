# Greenwald asset-value bridge

`build_greenwald_asset_value_bridge` converts explicit asset marks into the
existing liquidation or reproduction NAV model while preserving source
lineage. Both the bridge and the underlying `AssetValuation` model retain an
explicit reporting period, monetary unit and diluted-share unit, and validate
the period and scale pairing at construction and deserialization.

Asset names must be unique within a valuation so duplicate line items cannot
silently inflate net asset value. Every asset input cites attached evidence.
When an asset's adjusted value
differs from its reported value, the adjustment must have a rationale and bind
to an attached numeric analyst assumption. The assumption's signed value must
equal the difference between adjusted and reported values and its unit must
match the bridge unit; missing units are rejected rather than treated as
compatible. Diluted shares require an explicit share-count unit consistent
with the monetary scale (for example, USD millions pairs with million shares;
unscaled USD pairs with individual shares). Total liabilities, preferred
claims (including an explicit zero), and diluted shares must each cite
attached evidence.

The reporting period must identify the balance-sheet date/basis being valued
and must match the EPV period before the two are compared. The bridge carries
all referenced evidence IDs, adjustment assumption names,
and unresolved comparison IDs. It does not estimate asset haircuts, replacement
costs, business viability, liabilities, or share counts. Those remain explicit
inputs requiring analyst judgment and evidence. The bridge does not infer a
currency or share scale; callers must state both explicitly. A missing source
or mismatched assumption is rejected rather than inferred.
