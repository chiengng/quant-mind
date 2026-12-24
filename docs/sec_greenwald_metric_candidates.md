# SEC Greenwald metric mapping candidates

`map_sec_greenwald_metric_candidates` creates a review queue from SEC Company
Facts observations. It is intentionally not a canonical fact selector and does
not aggregate, rank, deduplicate, annualize, convert units, or resolve filing
amendments.

## Mapping contract

- A built-in mapping requires an exact `(taxonomy, tag)` registry entry.
- Custom taxonomy concepts remain unmapped unless the caller supplies an
  explicit `SecGreenwaldMetricDefinition` with its exact `namespace_uri`;
  labels and fuzzy text are not interpreted as mappings.
- Taxonomy concepts are checked by expanded QName namespace as well as local
  tag name. A custom mapping without an explicit namespace URI remains
  unverified rather than being treated as validated.
- The accession-matched taxonomy DTS is checked for an exact local concept
  name and QName. Missing DTS, missing concept and ambiguous QName matches
  remain distinct statuses.
- When taxonomy concept `periodType` is available, it must agree with both
  the mapping definition and the fact context (instant versus duration).
- The original `SecFact` is retained on every candidate. Thus the original
  unit, start/end dates, accession, form, filed date, fiscal metadata, value,
  taxonomy and tag remain directly available and competing observations are
  never collapsed.
- The Company Facts response `SecSource` (URL, SHA-256 and retrieval time) is
  attached when supplied by the collection flow. If it is unavailable, the
  review warns rather than fabricating response provenance.
- Company Facts observations do not carry dimensional contexts. This review
  does not claim that they are dimension-free; use the Inline XBRL/native XBRL
  evidence and filing-scoped dimensional review for dimensional context.
- A mapping without an accession-matched DTS is provisional
  (`taxonomy_not_supplied`), not validated.
- Empty input is reported as unknown coverage, not zero or evidence that a
  metric is absent.

## Current standard metric coverage

The explicit US-GAAP registry includes common candidates for:

- Income and cash flow: revenue, cost of revenue, gross profit, operating
  income, net income, operating cash flow, capital expenditures, depreciation
  and amortization, income taxes, pretax income, interest expense, advertising
  and research/development expense.
- Asset and liability evidence: cash, receivables, inventory, property/plant
  and equipment, goodwill, finite- and indefinite-lived intangibles, operating
  lease right-of-use assets, accounts payable, current liabilities, current
  debt, long-term debt and stockholders' equity. The registry also includes
  short-term investments, other current assets, deferred tax assets, current
  and noncurrent operating lease liabilities, pension obligations,
  noncontrolling interests and preferred stock claims. Current accrued liabilities are also registered as a separate exact-tag candidate.
- Shareholder claims and distributions: weighted-average diluted shares,
  common shares outstanding, common dividends paid and common share
  repurchases.

Multiple tags mapped to the same metric remain separate candidates. This
registry is a starting point for review coverage, not a complete taxonomy
mapping or a claim that the listed concepts are interchangeable.

## Period and unit context groups

The review also creates non-aggregating groups keyed by exact metric, exact
unit string, period start and period end. Each group points back to the original
candidate indices and records the tags and filing accessions represented.

- Different units remain in separate groups; no currency or scale conversion
  is attempted.
- Different reported periods remain in separate groups; no annualization,
  roll-forward or period alignment is attempted.
- Multiple tags or filing accessions within a group are flagged as competing
  candidates/versions. No authoritative concept or filing is selected.
- Unmapped facts are retained in the unmapped queue and are not placed into a
  canonical metric group.

These groups establish context comparability boundaries, not accounting
comparability or permission to aggregate the observations.

## Deliberate limitations

The initial standard registry covers a small set of common income-statement,
cash-flow and balance-sheet concepts. It is not a comprehensive US-GAAP
taxonomy map. Similar concepts can have different accounting meanings or
presentation; multiple tags mapped to the same metric remain separate
candidates. A successful exact mapping establishes only a declared concept
association, not accounting comparability, normalized earnings, valuation
eligibility or authority to choose a fact.


The exact US-GAAP `AccruedLiabilitiesCurrent` concept is mapped to
`accrued_liabilities_current` as an instant balance-sheet observation. It is
not assumed to be interchangeable with accounts payable or total current
liabilities.
