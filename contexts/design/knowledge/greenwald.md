# Model Greenwald asset value and earnings power

## Quick Summary

- **Purpose**: Define auditable domain contracts for Greenwald asset value, EPV, and downstream valuation comparisons.
- **Read when**: Adding or using asset-based valuation, earnings-power valuation, or downstream valuation comparisons.
- **Load next**: See the user-facing [Greenwald valuation guide](../../../docs/greenwald_valuation.md) and canonical models in `quantmind/knowledge/greenwald.py`.
- **Status**: Asset value, EPV, franchise-residual analysis, scenario sensitivity, margin-of-safety calculations, and criterion-level validation artifacts are implemented. Automated accounting adjudication, economic moat assessment, growth/fade valuation, and portfolio risk remain later work.

## Contents

- [Asset value](#asset-value)
- [Earnings Power Value](#earnings-power-value)
- [Evidence and assumptions](#evidence-and-assumptions)
- [Value-creation factors](#value-creation-factors)
- [Out of scope](#out-of-scope)

## Asset value

Asset valuation has an explicit basis: liquidation or reproduction. Business viability is separately represented as viable, non-viable, or uncertain. The model never chooses a basis from financial statements alone.

Each asset line records a reported amount and a user-supplied adjusted amount. A changed amount requires a rationale. Net asset value is adjusted assets less total liabilities and preferred claims; per-share value uses diluted shares.

## Earnings Power Value

EPV is a no-growth capitalization of sustainable earnings. Every normalization adjustment must use the same reporting period and unit as its parent metric; cross-period or cross-unit adjustments must be explicitly normalized before inclusion. The model starts with reported operating earnings, applies individually signed and explained normalization adjustments, applies an explicit normalized tax rate, deducts after-tax maintenance capital expenditure, and capitalizes the result at an explicit rate. Net debt is then deducted to derive equity value and diluted per-share value.

Maintenance capex is named and supplied after tax so the model does not quietly assume a tax shield. A negative sustainable earnings result remains negative; the model does not clamp values or invent a floor. The evidence-linked EPV bridge retains the selected normalized metric, each adjustment's provenance, and the mapping from every additional EPV input to its analyst assumption.

## Evidence and assumptions

The models inherit the knowledge provenance contract: an information cutoff and typed source are mandatory. Reported values and analyst adjustments are separate fields. Rationales explain changed asset values and earnings adjustments. Citations may be attached to the overall knowledge artifact.

SEC extraction can populate reported facts and source citations, but it cannot independently establish replacement costs, asset recovery rates, sustainable earnings, maintenance capex, normalized tax rates, or capitalization rates. Those remain explicit research assumptions.

## Out of scope

Asset value and EPV remain independent lenses, not additive components. Franchise-residual analysis, scenario sensitivity, and margin-of-safety comparison are implemented as deterministic contracts; they do not establish moat durability, choose analyst inputs, or make investment recommendations. Growth/fade valuation, value-creation factors, automated competitive-advantage assessment, and portfolio risk remain later work.


## Value-creation factors

The value-creation factor model computes return on invested capital (NOPAT divided by invested capital), the ROIC less WACC spread, economic profit (spread multiplied by invested capital), and implied growth (ROIC multiplied by the reinvestment rate). NOPAT, invested capital, WACC and reinvestment rate must be separately named, sourced, unit-aligned and cutoff-matched assumptions. Negative NOPAT remains negative; the calculation does not infer economic moat or value-creation durability.
