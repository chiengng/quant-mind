# Assess SEC evidence readiness for Greenwald research

## Quick Summary

- **Purpose**: Turn the existing SEC Greenwald dossier and source-coverage report into criterion-level readiness diagnostics.
- **Read when**: Reviewing whether the collected SEC evidence is adequate to begin analyst validation of a Greenwald criterion.
- **Load next**: Read the [public readiness guide](../../../docs/greenwald_sec_readiness.md), [dossier design](sec_greenwald_dossier.md), and [coverage design](sec_evidence_coverage.md).
- **Status**: Implemented as a pure post-index diagnostic. It makes no SEC requests and does not perform accounting or investment judgments.

## Contents

- [Inputs and outputs](#inputs-and-outputs)
- [Readiness semantics](#readiness-semantics)
- [Criterion source mapping](#criterion-source-mapping)
- [Boundaries](#boundaries)
- [Validation](#validation)
- [Table footnote coverage](#table-footnote-coverage)
- [Unresolved table footnote references](#unresolved-table-footnote-references)
- [Table dimension coverage](#table-dimension-coverage)

## Inputs and outputs

`assess_sec_greenwald_readiness(dossier)` consumes the existing `SecGreenwaldDossier` and its optional `SecEvidenceCoverageReport`. The collection flow exposes the resulting `SecGreenwaldReadinessReport` as `SecGreenwaldResearchBundle.readiness`.

The report contains one `SecGreenwaldCriterionReadiness` for asset value, liabilities and claims, earnings power, maintenance and reinvestment, franchise quality, management and governance, and growth. Each criterion includes issuer-linked evidence and candidate counts, mapped dossier topics, required and supporting source-family states, and limitations.

The original dossier records and their source IDs/locators are not copied, rewritten or reconciled by readiness.

## Readiness semantics

Criterion states:

- `evidence_available`: issuer-linked evidence exists and all required source families have records without recognized warnings.
- `partial`: evidence exists but a required source is missing, empty, has a warning, or coverage is unavailable.
- `limited`: evidence exists and a required source reports a configured limit or extraction problem.
- `candidate_only`: only cross-filer or CUSIP-filtered candidates were found for the mapped topics.
- `no_indexed_evidence`: at least one required source was supplied but no issuer-linked topic evidence was indexed.
- `not_supplied`: no required source family was supplied to the coverage report.
- `coverage_unavailable`: the dossier has no coverage report.

Source states preserve the exact source warning strings and distinguish available, not supplied, empty, warning, limited and unavailable coverage. Missing or empty evidence is never treated as proof that no SEC disclosure exists. Candidate ownership records are not counted as issuer-linked evidence.

## Criterion source mapping

Each criterion has an explicit mapping to one or more dossier topics and required/supporting SEC source families. Required sources determine the criterion state; supporting sources add context and limitations but do not alone downgrade an otherwise available criterion. The mapping is a conservative research-coverage heuristic, not a financial-statement classification or a claim that the source set is exhaustive.

## Boundaries

Readiness does not issue requests, use flow collection scopes to infer complete EDGAR coverage, choose authoritative amendments, reconcile comparison candidates, normalize accounting inputs, or make Greenwald investment judgments. The upstream coverage report, source scopes and dossier remain the authorities for collection bounds and provenance. SEC data alone cannot establish liquidation value, sustainable maintenance capex, normalized earnings, market share, retention, pricing power or franchise durability.

## Validation

Offline tests cover available evidence, empty source results, recognized truncation warnings, missing coverage reports and cross-filer ownership candidates. Flow tests verify that readiness is included in the unified research bundle.


## Table footnote coverage

Dimensional taxonomy review is performed for both Inline and native XBRL filings when a parsed taxonomy DTS is available for the same accession. Native XBRL dimension facts use the same structural-only taxonomy matcher; segment-disclosure candidate extraction remains separately scoped to Inline XBRL.

Automated readiness reports the number of accession-scoped footnote definitions carried by discovered segment and asset/claims tables, plus the number of cell-to-footnote links resolved against those definitions. These are extraction coverage diagnostics, not counts of accounting adjustments or a completeness assertion. Unlinked references and absent footnotes require inspection of the original filing.

Linked-footnote counts are counted per retained value-candidate cell after exact accession and footnote-ID matching. A single definition may be referenced by multiple cells; therefore link counts can exceed definition counts. They do not measure semantic completeness of footnote interpretation.


## Unresolved table footnote references

Readiness separately counts cell reference IDs that failed to resolve to a footnote definition within the same accession, for segment and asset/claims table candidates. This complements the resolved-link count: an unresolved count indicates a source-linkage gap requiring inspection, not a missing or zero accounting disclosure.


## Table dimension coverage

Readiness includes sorted counts of discovered table candidates by the exact segment/business-mix and asset/claims dimensions matched by the indexers. A candidate may match multiple dimensions, so dimension counts are not mutually exclusive and must not be summed as unique tables. These are keyword-based review leads, not proof that a disclosure is complete or that a metric is available.

Dimension counts are counted per discovered table candidate. A single table may contribute to more than one dimension, and separate filings may contain repeated tables. Do not interpret these counts as unique disclosures or as proof of full filing coverage.
