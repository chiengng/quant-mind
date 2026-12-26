# First Greenwald issuer valuation runbook

This runbook turns the readiness checklist into an execution sequence. It is
not an issuer recommendation, a valuation, or a substitute for source review.
Do not start a company-specific run until the issuer and valuation information
cutoff are explicitly approved.

## 1. Lock the research scope

Record, before collecting or selecting financial inputs:

- Legal issuer name, ticker and SEC CIK (verify all three agree).
- Valuation information cutoff, including timezone and the precise close/date
  convention for any market-price comparison.
- Financial reporting period(s), presentation currency and share-count scale.
- Whether the first output is a historical point-in-time valuation or a
  historical valuation compared with a later market-price observation.

The valuation cutoff controls which filings, amendments, facts, management
disclosures and analyst assumptions are admissible. A later market quote may
be compared only as a separately dated observation; it must not change the
historical information set. A 13F report-period end is not itself a valuation
cutoff.

## 2. Acquire the SEC snapshot once

Use `quantmind.flows.collect_sec_greenwald_research` with bounded start/end
dates and one consistent SEC contact User-Agent across all configs. The
existing orchestration example is
[`examples/flows/sec_greenwald_research.py`](../examples/flows/sec_greenwald_research.py).

Collection is deliberately sequential to respect SEC request pacing. Do not
parallelize SEC network calls. Preserve the returned bundle in full, including
raw source collections, `source_scopes`, coverage report, dossier, readiness
report, warnings and source hashes. The dossier is an index, not a replacement
for original filings.

Use the shortest acquisition window that still covers the required reporting
history and material events. Include enough prior periods to understand
normalization, seasonality and reinvestment, but do not assume that a longer
collection window automatically improves evidence quality. Review all
configured limits and warnings before calling the snapshot complete.

Form 13F is optional and requires a separately reviewed CUSIP crosswalk. Do
not infer CUSIPs from a ticker. A 13F row is a manager-reported security
position, not proof of beneficial ownership or issuer-level business value.

## 3. Adjudicate source evidence

Create a source-to-input ledger. For each material reported figure, retain:

- Evidence ID, SEC accession, form, filing date and report period.
- Original source URL and SHA-256, retrieval time and source filename/locator.
- Concept/tag, dimensions, unit, period start/end or instant.
- Whether the value is as-filed, amended, derived or analyst-adjusted.
- Competing observations and the reason one is selected—or why the conflict
  remains unresolved.

Compare observations only after aligning concept, dimensions, units and
reporting periods. A later amendment is not silently substituted into an
earlier information set. A missing fact or empty collection is a coverage gap,
not zero and not proof that the disclosure does not exist.

## 4. Run independent research workstreams

After the shared SEC snapshot is fixed, the following work can proceed in
parallel. Each workstream must use the same issuer, valuation cutoff, reporting
period, currency and share-count scale.

### A. Asset value

Review cash and equivalents, receivables, inventory, other working capital,
property and equipment, investments, goodwill/intangibles, pension and other
material assets, liabilities, leases, preferred claims and diluted shares.
For each material asset, distinguish reported book value from the chosen
liquidation or reproduction estimate. State haircuts, replacement assumptions
and supporting evidence explicitly.

### B. Earnings power

Build a period-consistent operating-earnings history. Identify unusual items
individually; do not remove a cost merely because it is labelled restructuring,
impairment or acquisition-related. Document each signed adjustment, tax
treatment, evidence IDs and unresolved comparisons.

Estimate sustainable maintenance capex separately from growth investment.
SEC capex totals alone may not establish that split. Document the method,
external corroboration and uncertainty.

### C. Capital structure and share count

Reconcile cash, debt, leases, pension and other senior claims, preferred
securities, minority interests where relevant, options/RSUs and diluted shares.
Use matching units and the same share-count convention in NAV, EPV and per-share
outputs. Do not net or double-count claims.

### D. Business and franchise quality

Review products, customers, channels, competitors, industry structure, pricing,
market share, retention, reinvestment needs, regulation and management
capital allocation. SEC topic matches are discovery aids; corroborate material
claims with original filings and suitable external sources. A positive
franchise residual is not proof of a durable moat.

## 5. Converge on model inputs

Create one reviewed input ledger before calculating:

| Input group | Required treatment |
|---|---|
| Reported metrics | Exact source, period, unit, dimensions and cutoff |
| Asset marks | Reported value, adjusted value, rationale and evidence |
| Earnings normalization | Signed adjustment, rationale, period/unit match and evidence |
| EPV assumptions | Tax rate, after-tax maintenance capex, capitalization rate, net debt and diluted shares; each named, sourced and dated |
| Market price | Price, currency, venue/close convention, source and separate observation date |
| Margin of safety | Explicit dimensionless analyst policy assumption and rationale |

Resolve or explicitly retain every material comparison conflict. Confirm that
the EPV bridge retains the selected normalized metric and input-to-assumption
bindings, and that the asset bridge retains per-asset evidence and assumption
lineage.

## 6. Calculate and review

Calculate liquidation/reproduction NAV and no-growth EPV as independent lenses.
Do not add them together without a separately justified method. Run scenario
sensitivities on material asset marks, normalized earnings, maintenance capex,
capitalization rate and net debt. Include negative and downside cases; do not
force a positive valuation.

The margin-of-safety comparison is a mechanical calculation, not a buy/sell
recommendation. By default, price and valuation cutoffs must match. A later
price observation requires an explicit subsequent-price comparison mode and
must remain separately dated. Never backfill the historical valuation with
post-cutoff facts.

## 7. First-valuation exit gate

Do not publish a point estimate as a completed first valuation until all are
true:

- Issuer and information cutoff are explicitly approved.
- SEC snapshot, source scopes, warnings, hashes and coverage limitations are
  attached and reviewed.
- Material reported facts have evidence IDs, aligned periods/units and
  reviewed competing observations.
- Every asset mark, normalization and EPV assumption has a rationale, source
  and as-of date.
- Maintenance capex and franchise judgments are separately researched rather
  than inferred from reported totals.
- NAV and EPV remain independent, with material sensitivities shown.
- Unresolved issues, missing evidence and model limitations are visible.
- Tests and a reproducible research artifact accompany the outputs.

If a gate is not met, publish a readiness gap report and do not manufacture a
point estimate.

## Related implementation

- [First valuation readiness matrix](greenwald_first_valuation_readiness.md)
- [Unified SEC dossier](greenwald_sec_dossier.md)
- [Greenwald valuation model](greenwald_valuation.md)
- [Asset-value bridge](greenwald_asset_value_bridge.md)
- [EPV bridge](greenwald_epv_bridge.md)
- [Valuation scenarios](greenwald-valuation-scenarios.md)
- [Margin-of-safety comparison](greenwald-margin-of-safety.md)
- [Market-data source decision and adapter contract](engineering/greenwald-market-data-design.md)
