# SIC-based equity business classification

`classify_equity_from_sic` provides a deterministic first-pass candidate
classification from a four-digit SEC Standard Industrial Classification code.

It is deliberately conservative:
- the result records the SIC code, broad industry group, candidate business
  archetype, candidate valuation methods, rationale and limitations;
- it always requires human review;
- ambiguous and unrecognised SIC codes return manual method selection rather
  than defaulting to a generic DCF or Greenwald EPV; and
- a REIT SIC code is labelled a REIT candidate, not proof of legal REIT status.

## Current specialist rules

The initial rules cover banks, insurers, REIT candidates, other real estate,
regulated utilities, oil and gas, mining, pharmaceuticals, software,
telecommunications, consumer staples, retailers, wholesalers and industrials.

The rules are an issuer-level SIC heuristic. They do not read segment revenue,
determine whether an issuer is diversified, identify regulated subsidiaries,
or inspect its accounting. A company with several material business lines
should be escalated to segment-level classification and potentially
sum-of-the-parts valuation.

## Valuation method selection

The returned methods are candidates, not an instruction to run every model.
For example:
- banks are routed away from industrial enterprise-value DCF by default;
- insurers receive insurance-specific candidate methods;
- REITs receive NAV/FFO candidates, subject to confirming REIT status;
- commodity producers receive cycle-normalized DCF and asset-NAV candidates;
- pharma receives pipeline-aware rNPV candidates; and
- mature consumer and industrial businesses may be candidates for Greenwald
  EPV, DCF and asset-reproduction analysis.

No classification automatically asserts a moat, earnings quality, asset value,
maintenance capex, or valuation assumptions. The next integration step is to
populate SIC from SEC issuer submissions and combine it with business
descriptions and segment revenue before approving a valuation family.


## Segment revenue concentration review

`build_greenwald_segment_mix_analysis` calculates a disclosed segment revenue
concentration index (sum of squared segment revenue shares) and its reciprocal
(effective segment count) only when the analyst explicitly confirms complete
revenue coverage and the sourced shares sum to exactly 100%. Segment shares
must be separate, dimensionless, cutoff-matched assumptions. Incomplete or
unconfirmed coverage retains the disclosed share total and largest disclosed
segment but withholds concentration metrics. This avoids treating omitted
segments, unallocated revenue or incomplete filings as zero. Segment labels
remain descriptive evidence; the model does not infer a business archetype,
segment economics, or a sum-of-the-parts valuation.
