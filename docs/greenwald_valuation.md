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
Per-share value divides that amount by diluted shares. The evidence-linked
asset bridge retains each asset input alongside its own evidence IDs and any
adjustment-assumption name, so the mapping from a reported line to its support
is not lost in the aggregate bridge lineage. The nested `AssetValuation`
remains the compact calculation result. Older bridge artifacts without this
optional per-line detail remain readable, but cannot provide that mapping.
No recovery rates, replacement costs, hidden asset categories, or liability
estimates are inferred.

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

## Growth/fade valuation

Use `build_greenwald_growth_fade_valuation` only after a normalized EPV bridge
has been explicitly reviewed. The model starts with that bridge's sustainable
earnings and requires separately sourced, cutoff-matched assumptions for each
explicit forecast year's growth rate, terminal growth, discount rate and
preferred claims. It discounts year-end sustainable-earnings projections and
a Gordon-growth terminal value after the final forecast year, then deducts the
EPV bridge's net debt and the explicit preferred claim before dividing by its
diluted share count.

The growth path is not estimated from historical SEC facts. A discount rate
must exceed terminal growth; all rates are dimensionless and preferred claims
must use the EPV monetary unit. Negative starting sustainable earnings remain
negative through the calculation. The output validates its projections and
present values against the attached assumptions and retains the original EPV
bridge, cutoff, source and assumption lineage. This is a calculation contract,
not evidence that any growth or discount assumption is economically justified.

## Accounting normalization inputs

Use `GreenwaldAccountingNormalization` to preserve selected reported metrics separately from analyst adjustments. Each `GreenwaldNormalizedMetric` records its reported value, unit, normalized period, optional source `reported_period`, evidence IDs and selection rationale; its normalized value is the reported value plus signed, explicitly sourced adjustments. `reported_period` makes an LTM roll-forward or other cross-period construction explicit rather than implying the base reported value came from the target period. Adjustments must cite attached SEC/dossier evidence, an attached analyst assumption, or both. Unresolved comparison IDs remain visible rather than being silently adjudicated. See the [accounting normalization design](../contexts/design/knowledge/greenwald_accounting.md).

This model does not choose authoritative facts, interpret taxonomy semantics, or decide whether an item is genuinely non-recurring. Those remain explicit research judgments.

## Criterion-level assessments

Use GreenwaldAssessment to record one criterion-level conclusion without collapsing the research into an aggregate score. The model keeps dossier evidence references, reproducible derived values, analyst assumptions, outstanding external research requirements, and limitations in separate typed fields. Every derived value must reference evidence IDs attached to the same assessment. An assessment marked supported or contradicted must cite evidence or a derived value. An external requirement marked provided must identify its supporting evidence IDs.

The assessment status is supported, contradicted, incomplete, or not_assessed. These are research states, not investment ratings. The model does not determine the status automatically or infer evidence quality from the number of references. See the [criterion-level assessment example](../examples/knowledge/greenwald_assessment.py) and the [validation architecture](../contexts/design/knowledge/greenwald_validation.md).

## Integrated research sequence

The valuation contracts can be assembled into an auditable research sequence.
This is a workflow, not an automatic conclusion:

1. **Establish the evidence boundary.** Collect the SEC filing archive,
   structured facts, XBRL, footnotes, filing narratives and tables. Record each
   source family's configured and observed date/form scope, coverage warnings,
   readiness state and unresolved evidence conflicts. An empty or bounded
   collection is not proof that a disclosure does not exist. See the
   [SEC Greenwald dossier](greenwald_sec_dossier.md) and
   [SEC readiness report](greenwald_sec_readiness.md).
2. **Normalize selected accounting metrics.** Keep as-filed values, selected
   facts, signed adjustments, units, periods, evidence IDs and analyst
   assumptions distinct. Do not silently resolve conflicting SEC facts or
   label an item non-recurring without an explicit rationale. See the
   [evidence comparison](greenwald_evidence_comparison.md) and
   [EPV bridge](greenwald_epv_bridge.md).
3. **Calculate the two independent value lenses.** Build a liquidation or
   reproduction asset-value bridge and a no-growth EPV bridge from explicit
   inputs. Do not add NAV and EPV together. Missing liabilities, preferred
   claims, diluted shares, maintenance capex or other inputs must remain
   unresolved rather than becoming zero.
4. **Examine the franchise residual.** The franchise-value analysis compares
   earnings-power equity value with reproduction net asset value. A positive
   residual is a calculated difference, not by itself proof of a durable
   competitive advantage. See the
   [franchise-value analysis](greenwald_franchise_value.md).
5. **Stress the assumptions.** Evaluate named bear/base/bull or other explicit
   scenarios with sourced analyst assumptions and matching information
   cutoffs. Scenario outputs are deterministic sensitivities; they do not
   assign probabilities or choose a preferred case. See
   [valuation scenarios](greenwald_valuation_scenarios.md).
6. **Compare with a dated market observation.** Select an explicit NAV or EPV
   reference, calculate the implied discount and maximum entry price for a
   stated margin of safety, and preserve the price observation's date/source.
   This is a mechanical comparison, not a buy/sell recommendation. See the
   [margin-of-safety analysis](greenwald-margin-of-safety.md).

## Reverse valuation: price-implied earnings hurdle

Use `build_greenwald_reverse_valuation` to solve for the normalized operating
earnings required to support a dated share price while holding the existing
EPV bridge assumptions constant:

1. Implied equity value = market price per share x diluted shares.
2. Implied enterprise value = implied equity value + net debt.
3. Implied sustainable earnings = implied enterprise value x capitalization rate.
4. Implied normalized operating earnings = (implied sustainable earnings +
   after-tax maintenance capex) / (1 - normalized tax rate).
5. Implied earnings multiplier = implied normalized operating earnings /
   baseline normalized operating earnings.

The result retains both the EPV bridge and the market-price observation,
including their separate dates, evidence and assumption lineage. A subsequent
market-price observation is permitted; a price before the valuation cutoff is
not.

This is an earnings hurdle, not an implied revenue growth rate, forecast CAGR,
or probability-weighted forecast. It assumes the supplied tax, maintenance
capex, capitalization rate, net debt and share count remain unchanged. To
translate the hurdle into a growth path requires an explicit forecast horizon,
reinvestment assumptions and a separate multi-period model. The output is a
mechanical reverse calculation, not an investment recommendation.

## Important boundaries

The repository now contains deterministic contracts for evidence readiness,
accounting normalization, asset value, EPV, franchise residuals, scenario
analysis and margin-of-safety arithmetic. It does not automatically supply
economically correct asset marks, maintenance-capex estimates, sustainable
earnings, competitive-advantage conclusions, or external industry research.
Those remain company-specific analyst work and must be documented as such.
Portfolio construction and investment decisions are outside these contracts.

A first company valuation is complete only when the evidence dossier and all
material assumptions are populated for one named issuer and point-in-time
cutoff, the calculations reconcile, unresolved conflicts and external research
requirements remain visible, and the final report can be reproduced from its
inputs. Facts, calculations, analyst assumptions and external evidence must
not be presented as interchangeable categories.
