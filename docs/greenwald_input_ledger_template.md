# Greenwald issuer input ledger template

Use one copy of this template per issuer and valuation case. Keep it empty until
the issuer and information cutoff are approved. Do not copy illustrative
example values into a live case.

The ledger is the convergence point for parallel research workstreams. Every
workstream must use the same issuer, valuation cutoff, reporting currency and
share-count scale. Preserve reported facts, analyst estimates and unresolved
judgments as separate records.

## Case control

| Field | Approved value | Evidence / approval note |
|---|---|---|
| Legal issuer name |  |  |
| Ticker / exchange |  |  |
| SEC CIK |  |  |
| Valuation information cutoff (with timezone) |  |  |
| Reporting period(s) |  |  |
| Presentation currency |  |  |
| Monetary unit scale |  |  |
| Diluted-share unit scale |  |  |
| Historical valuation or historical valuation + later price comparison |  |  |
| Research snapshot ID / SHA-256 |  |  |

## Source and reported-observation register

Add one row per reported observation. Do not overwrite competing observations;
give each one its own row and link them with a comparison ID.

| Evidence ID | Source family | Accession / document | Form | Filing date | Report date / period | Concept / tag | Dimensions | Raw value | Unit | URL / locator | SHA-256 | Retrieved at | In cutoff? |
|---|---|---|---|---|---|---|---|---:|---|---|---|---|---|
|  |  |  |  |  |  |  |  |  |  |  |  |  |  |

## Source adjudication and comparison register

| Comparison ID | Evidence IDs | Difference / conflict | Period and unit aligned? | Amendment / custom-tag review | Analyst disposition | Rationale | Still unresolved? |
|---|---|---|---|---|---|---|---|
|  |  |  |  |  |  |  |  |

A missing observation is a collection gap, not zero. A source comparison is not
an automatic selection of the authoritative value.

## Asset-value workstream

Record reported balances and analyst marks separately. Use one row per material
asset, liability or senior claim. Keep the valuation basis explicit.

| Line item | Reported value | Reported evidence IDs | Adjusted value | Adjustment amount | Unit / period | Assumption name | Rationale / method | Supporting evidence IDs | Confidence / unresolved issue |
|---|---:|---|---:|---:|---|---|---|---|---|
|  |  |  |  |  |  |  |  |  |  |

| Asset valuation control | Value / rationale |
|---|---|
| Chosen basis (liquidation or reproduction) |  |
| Business viability assessment and evidence |  |
| Total liabilities and included claims |  |
| Preferred claims |  |
| Minority interests / other senior claims |  |
| Diluted shares and source |  |
| Currency and monetary scale |  |

## Normalized earnings workstream

Choose a reported operating-earnings metric with an explicit period and unit.
Do not assume an unusual item is non-recurring based only on its label.

| Metric / adjustment | Signed amount | Unit | Period | Evidence IDs | Assumption name | Rationale | Recurring / non-recurring judgment | Comparison IDs |
|---|---:|---|---|---|---|---|---|---|
| Reported operating earnings |  |  |  |  |  |  |  |  |
| Adjustment |  |  |  |  |  |  |  |  |
| Adjustment |  |  |  |  |  |  |  |  |

| Normalization control | Value / rationale |
|---|---|
| Selected metric identity |  |
| Reporting period and currency |  |
| Tax treatment of adjustments |  |
| Material seasonality / cyclicality |  |
| Unresolved comparisons |  |

## EPV assumption register

Each assumption must be named, dated at the valuation cutoff, sourced and
explained. Maintenance capex is an after-tax amount in the EPV input contract.

| Required input | Value | Unit | As-of date | Assumption name | Source / evidence ID | Rationale / estimation method | Sensitivity range |
|---|---:|---|---|---|---|---|---|
| Normalized tax rate |  |  |  |  |  |  |  |
| After-tax maintenance capex |  |  |  |  |  |  |  |
| Capitalization rate |  |  |  |  |  |  |  |
| Net debt |  |  |  |  |  |  |  |
| Diluted shares |  |  |  |  |  |  |  |

## Franchise and external research workstream

| Topic / claim | Evidence / source | Observation date | What it supports | What it does not establish | Confidence / open question |
|---|---|---|---|---|---|
| Product and customer economics |  |  |  |  |  |
| Industry structure and competitors |  |  |  |  |  |
| Pricing power / market share |  |  |  |  |  |
| Retention / distribution |  |  |  |  |  |
| Reinvestment requirements |  |  |  |  |  |
| Management / capital allocation |  |  |  |  |  |
| Regulation / litigation / other risks |  |  |  |  |  |

## Market-price observation

Keep the market-price observation separate from the valuation information
cutoff. If the quote is later, it is a subsequent observation and must not
change which financial information was admissible in the valuation.

| Field | Observation |
|---|---|
| Price per share |  |
| Currency |  |
| Exchange / security class |  |
| Price date and timezone |  |
| Close / intraday convention |  |
| Source URL / evidence ID |  |
| Retrieval timestamp |  |
| Corporate-action / share-class adjustment |  |
| Same cutoff as valuation? |  |
| If later, explicit subsequent-price comparison enabled? |  |

## Margin-of-safety policy assumption

| Field | Value |
|---|---|
| Required discount (dimensionless ratio) |  |
| Assumption name |  |
| As-of date (must match valuation cutoff) |  |
| Source / policy reference |  |
| Rationale |  |

## Calculation outputs and sensitivity review

| Output | Base case | Downside | Upside | Key drivers / explanation |
|---|---:|---:|---:|---|
| Liquidation / reproduction NAV |  |  |  |  |
| NAV per diluted share |  |  |  |  |
| No-growth EPV |  |  |  |  |
| EPV per diluted share |  |  |  |  |
| Franchise residual (if calculated) |  |  |  |  |
| Margin-of-safety comparison |  |  |  |  |

NAV and EPV are independent lenses. Do not add them together without a
separately justified method. A positive franchise residual is not proof of a
durable moat. A mechanical margin-of-safety status is not a buy/sell
recommendation.

## Open issues and sign-off

| Issue ID | Missing evidence / unresolved judgment | Impacted output | Owner / workstream | Next action | Status |
|---|---|---|---|---|---|
|  |  |  |  |  |  |

- [ ] Issuer and valuation cutoff approved.
- [ ] SEC source snapshot, warnings, source scopes and hashes reviewed.
- [ ] Competing reported observations adjudicated or explicitly left unresolved.
- [ ] Periods, units, currency and diluted-share scale reconciled.
- [ ] Asset marks and EPV assumptions have source, rationale and as-of date.
- [ ] Maintenance-versus-growth capex judgment independently supported.
- [ ] Franchise claims corroborated beyond topic labels or management assertions.
- [ ] NAV and EPV presented separately with material sensitivities.
- [ ] Market-price date and cutoff relationship clearly labelled.
- [ ] Validation report, reproducible artifact and test run attached.
