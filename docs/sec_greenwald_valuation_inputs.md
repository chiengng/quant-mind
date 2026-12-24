# SEC Greenwald valuation input candidates

`build_sec_greenwald_valuation_input_review` organizes exact-tag metric
candidates and filing-level segment disclosure candidates into the evidence
families used by a Greenwald-style valuation review.

## Families

- Asset value: cash, inventory, receivables, PPE, goodwill, intangibles,
  operating lease assets, short-term investments, other current assets, deferred
  tax assets and total assets.
- Liabilities and claims: total/current liabilities, payables, current debt
  and long-term debt, current/noncurrent operating lease liabilities, pension
  obligations, noncontrolling interests and preferred stock claims.
- Earnings power: revenue, cost of revenue, gross profit, operating income,
  net income, pretax income, income tax expense and interest expense.
- Maintenance and reinvestment: operating cash flow, capital expenditures and
  depreciation/amortization.
- Share count: weighted-average diluted shares and common shares outstanding.
- Owner earnings: operating income, income tax expense, depreciation and\n  amortization, capital expenditures and operating cash flow as separate\n  evidence components.\n- Franchise quality: filing-level segment/business-mix review candidates.

Each metric input points to indices in the original metric candidate review
and its exact period/unit groups. Segment counts point to the filing-level
segment reviews. Original facts, sources, taxonomy validation states, units,
periods and accession metadata remain in those nested reviews.

## Deliberate limits

Working-capital components are indexed independently. The review does not net assets against liabilities, treat current debt as operating working capital, infer changes between periods, or calculate a working-capital adjustment. Components may overlap with broader balance-sheet aggregates and must not be added together without accounting review.\n\nThis is an evidence assembly layer, not a valuation engine. It does not choose
one fact, normalize earnings, convert currencies, annualize periods, estimate
maintenance capex, value tangible or intangible assets, infer segment economics,
or calculate EPV, reproduction value or franchise value. Missing metric
candidates are reported as unknown coverage, not zero or proof that a metric
does not exist. Explicitly mapped metrics outside the current family registry
remain listed as unassigned candidates rather than being discarded. Provisional
taxonomy mappings remain provisional.
