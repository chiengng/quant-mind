# SEC Greenwald segment disclosure candidates

`assess_sec_greenwald_segment_disclosures` turns filing-level dimensional
fact observations and their accession-matched taxonomy assessments into an
unaggregated review queue.

## What it does

- Emits one candidate per original fact/dimension pair.
- Retains the full `SecDimensionalFactObservation` and corresponding taxonomy
  assessment, including context, period, unit reference, raw value, parsed
  Decimal value, precision/decimals, axis/member QName, taxonomy status and
  source URLs already carried by the assessment.
- Resolves a unit reference only to the original Inline XBRL unit definition.
- Classifies a small set of exact US-GAAP concept names as revenue, operating
  income, assets, depreciation/amortization or capital expenditures; other
  standard concepts and issuer extensions remain distinct/unclassified.
- Classifies a small set of exact US-GAAP axis names as business segment,
  product/service, geography or major customer.
- Leaves issuer extension axes and all other axes unclassified.
- Flags typed dimensions, nil/unparsed facts, unresolved units and incomplete
  taxonomy membership for manual review.

## What it does not do

It does not infer reportable segment status from labels, names or narrative
text; aggregate members; calculate segment revenue or margins; annualize or
convert units; reconcile segment totals to consolidated statements; rank
segments; or infer business economics. Measure classification is an exact-tag
review hint only; it does not validate the accounting meaning of an issuer
extension or imply that a reported amount is segment revenue.

The module is an independent review component. Integration into the unified
SEC Greenwald collection bundle is a follow-on step, so the existing flow
behavior remains unchanged in this change.
