# Greenwald SEC evidence readiness

The SEC Greenwald research flow now returns a criterion-level readiness report alongside its source collections, coverage report and unified dossier. The readiness report is a diagnostic of the supplied SEC evidence, not an investment rating or a conclusion that a Greenwald criterion has passed.

## Example

~~~python
from quantmind.flows import collect_sec_greenwald_research

bundle = await collect_sec_greenwald_research(
    "EXM",
    # Supply the SEC source configurations documented by the collection flow.
    **sec_source_configs,
)

for item in bundle.readiness.criteria:
    print(item.criterion, item.status, item.evidence_count, item.candidate_count)

earnings = bundle.readiness.by_criterion("earnings_power")
for source in earnings.required_sources:
    print(source.source_kind, source.status, source.record_count)
~~~

The collection flow continues to acquire SEC sources sequentially. Readiness is computed after the dossier and coverage report have been assembled; it makes no additional network requests.

## Criterion states

| State | Meaning |
|---|---|
| `evidence_available` | Issuer-linked dossier evidence exists and every required source family has indexed records without recognized collection warnings. This is a starting point for analyst review, not proof of completeness. |
| `partial` | Evidence exists, but one or more required source families were not supplied, returned no records, lack a coverage report, or have review warnings. |
| `limited` | Evidence exists, but a required source reports a configured limit or extraction problem. |
| `candidate_only` | The dossier contains only cross-filer or CUSIP-filtered candidates for the mapped topics; these are not counted as issuer-linked evidence. |
| `no_indexed_evidence` | At least one required source was supplied, but no issuer-linked records were indexed for the mapped topics. |
| `not_supplied` | None of the required source families was supplied in the coverage report. |
| `coverage_unavailable` | No source coverage report was attached, so completeness cannot be assessed. |

The report includes separate required and supporting source-family states. Source states distinguish available records, not-supplied sources, empty results, warnings and recognized truncation/limit failures. The full source warning text is retained. A source that returned zero rows is not evidence that the SEC has no relevant disclosure.

## Greenwald criteria and source scope

The report covers asset value, liabilities and claims, earnings power, maintenance and reinvestment, franchise quality, management and governance, and growth. Each criterion maps to relevant dossier topics and required and supporting SEC source families. The mappings are explicit and deterministic; they are coverage heuristics, not accounting rules.

The dossier's evidence IDs, source locators, association status and original typed source records remain unchanged. Candidate ownership records are reported separately from issuer-linked evidence. The report also carries the coverage snapshot hash so a readiness assessment can be associated with the specific SEC source snapshot. The automated-input summary separately counts table footnote definitions, resolved cell-to-footnote links, and unresolved cell references for segment and asset/claims tables. It also reports category-level capital-structure/risk discovery counts when that index is supplied. These are source-extraction and linkage diagnostics, not assertions that disclosures are complete or that a risk is material.

## Boundaries

Readiness does not select authoritative facts or amendments, reconcile conflicting observations, normalize earnings, classify maintenance capex, appraise assets, or decide whether a business has a durable competitive advantage. It does not prove complete EDGAR coverage. Configured collection bounds and parser behavior remain visible in the upstream collection scopes, coverage warnings and dossier warnings. Human research is still required to resolve assumptions and external-data requirements.

See the [Greenwald validation architecture](../contexts/design/knowledge/greenwald_validation.md) for the full evidence-to-assessment implementation sequence.
