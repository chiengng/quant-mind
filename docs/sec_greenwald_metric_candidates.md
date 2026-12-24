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

## Deliberate limitations

The initial standard registry covers a small set of common income-statement,
cash-flow and balance-sheet concepts. It is not a comprehensive US-GAAP
taxonomy map. Similar concepts can have different accounting meanings or
presentation; multiple tags mapped to the same metric remain separate
candidates. A successful exact mapping establishes only a declared concept
association, not accounting comparability, normalized earnings, valuation
eligibility or authority to choose a fact.
