## Quick Summary

- **Purpose**: Define the evidence-to-assessment architecture for auditable Greenwald validation.
- **Read when**: Extending SEC evidence into accounting normalization, Greenwald assessments, valuation, or validation reports.
- **Load next**: Read the [SEC dossier design](../preprocess/sec_greenwald_dossier.md), [SEC coverage design](../preprocess/sec_evidence_coverage.md), and [existing valuation contracts](greenwald.md).
- **Status**: SEC collection, evidence dossier, coverage diagnostics, accounting-normalization contracts, asset/EPV bridges, franchise-residual and scenario models, margin-of-safety calculations, and criterion-validation roll-up are implemented. The remaining work is chiefly issuer-specific evidence adjudication, economic assessment, and an integrated research artifact; see the requirement matrix in `docs/greenwald_first_valuation_readiness.md`.

## Contents

- [Current Baseline](#current-baseline)
- [Implementation Sequence](#implementation-sequence)
- [Evidence Contract](#evidence-contract)
- [Assessment Boundaries](#assessment-boundaries)
- [Acceptance Criteria](#acceptance-criteria)

## Current Baseline

The implementation already provides a substantial SEC evidence pipeline:

| Capability | Current implementation | Boundary or remaining work |
|---|---|---|
| Company identity, submissions, Company Facts | SEC financial collector and historical submissions support | Bounded by configured forms and date filters |
| Financial Statement and Notes | Source-faithful SEC DERA archive parsing and indexing | Bounded by selected archive periods, rows and source availability |
| Inline XBRL and native XBRL | Facts, contexts, units, dimensions and source records | Does not choose an authoritative duplicate or amendment |
| Taxonomy and calculation relationships | Taxonomy parsing and calculation-network checks | Relationship checks do not prove accounting correctness |
| Filing archive and narratives | Filing documents, narrative sections and source locators | Archive and artifact limits remain configurable |
| Tables and footnotes | Addressable HTML/Markdown tables, cells and footnotes | Configured table, row, cell and text limits can truncate evidence |
| Capital structure and risk | Source-linked risk discovery leads | Leads require interpretation and may need external verification |
| Beneficial ownership | Cross-filer 13D/G search, resolved primary filing and candidate artifacts | Candidate status is retained until subject issuer/security are verified |
| Insider transactions | Issuer-CIK-filtered Forms 3/4/5 datasets | Dataset association is not a full ownership conclusion |
| Institutional holdings | Optional CUSIP-filtered 13F collection | Requires caller-supplied CUSIP crosswalk; not proof of beneficial ownership |
| Evidence coverage and refresh | Source scopes, observed coverage, warnings, hashes and refresh diffs | A report describes returned inputs; it cannot guarantee all EDGAR disclosures were collected |
| Unified Greenwald dossier | Issuer-scoped records, topic coverage, filing history and comparison candidates | Does not select authoritative facts or resolve accounting conflicts; valuation is a separate downstream layer |
| Asset valuation and EPV | Explicit adjusted asset lines, normalized accounting inputs and evidence-linked calculation bridges | Analyst assumptions remain caller-supplied; no automated appraisal or sustainable-earnings policy |
| Franchise residual and scenario sensitivity | Franchise-value residual, scenario calculations and margin-of-safety artifacts | Calculations do not establish moat durability or select assumptions; growth/fade valuation and portfolio risk remain unimplemented |

The principal existing seams are collect_sec_greenwald_research, index_sec_evidence_coverage, index_sec_greenwald_dossier, and the frozen models in quantmind/knowledge/greenwald.py. Extend these seams rather than creating a parallel SEC collector or a second dossier.

## Implementation Sequence

### 1. Audit the existing implementation

Maintain a requirement-to-source-to-output matrix using code and tests as the authority. Record each requirement as implemented, partial, missing, or not obtainable from SEC sources. Include the relevant source module, public result, test and explicit bounds. Revisit the matrix when a stage is completed.

### 2. Establish a canonical evidence contract

Downstream assessments must refer to existing dossier evidence IDs and preserve the original source locator. Any new assessment input must distinguish reported observations, derived calculations, analyst assumptions and external evidence. Preserve accession, form, filing/report period, dimensions, source URL/hash and retrieval time where available. Do not copy raw SEC source objects into a lossy generic dictionary.

### 3. Strengthen completeness and readiness checks

Build on SecEvidenceCoverageReport and SecGreenwaldDossier.topic_coverage; do not duplicate them. A readiness assessment should distinguish unavailable source, unrequested scope, extraction failure, configured truncation, no indexed evidence and candidate-only evidence. Missing evidence is never evidence of absence. Expose collection scopes and warnings that qualify any downstream conclusion.

### 4. Normalize accounting inputs

Add deterministic, Decimal-based transformations only where accounting semantics are explicit and tested. Reconcile statement observations across source families without silently selecting a winner. Preserve reported values alongside normalized values and adjustments. Handle debt-like claims, leases, pensions, minority interests, preferred claims, working capital, goodwill, impairments, stock compensation, unusual items and discontinued operations as evidence-supported categories. Ambiguous classification must remain unresolved rather than be guessed.

### 5. Implement criterion-level Greenwald assessments

Build on the existing typed `GreenwaldAssessment` and `GreenwaldValidationReport` contracts. Expand criterion-specific findings and external evidence support for asset value, liabilities and claims, earnings power, maintenance/reinvestment, competitive advantage, management/capital allocation, and growth. Reuse existing AssetValuation and EarningsPowerValuation contracts where appropriate. Do not force a criterion into a numeric score when available evidence cannot support one.

### 6. Extend valuation and sensitivity analysis

Keep valuation calculations deterministic and separate from evidence acquisition. Asset-value and EPV are the foundational valuation lenses; franchise-residual and scenario calculations now exist, but must be grounded in explicit economic assessments and assumptions. An explicit-assumption growth/fade calculation is also implemented from an EPV bridge; it automates discounting, not the selection or validation of growth, terminal growth or discount-rate inputs. Every output must disclose assumptions, units, time basis, per-share denominator and sensitivity to material inputs. Asset value and EPV remain independent valuation lenses unless a separately justified combination method is introduced.

### 7. Validate conclusions and contradictions

Compare evidence and derived metrics across periods and source families. Surface contradictions, missing inputs, candidate-only evidence, stale sources and unsupported assumptions. Distinguish a mechanical validation failure from an analyst question. An overall conclusion must retain criterion-level findings and explain its confidence; do not introduce an opaque aggregate Greenwald score.

### 8. Integrate and verify end to end

Expose one intent-oriented research operation only when the full input-to-artifact contract is ready. Keep preprocessing deterministic and SEC acquisition sequential to respect request pacing. Add offline tests, focused examples, documentation and catalog entries for public behavior. Verify historical filings, amendments, custom taxonomy, missing/truncated artifacts, conflicting observations, negative sustainable earnings and reproducibility.

## Evidence Contract

Every assessment finding must identify:

- **Reported evidence**: exact dossier evidence IDs and source locators supporting the observation.
- **Derived value**: deterministic formula, input evidence IDs, units and period alignment.
- **Analyst assumption**: explicit value, rationale, author/source and as-of date; never mislabelled as an SEC fact.
- **External evidence requirement**: the fact that is needed, why SEC filings cannot establish it, and whether it is outstanding or supplied.
- **Limitation**: coverage gaps, configured bounds, unresolved conflicts and confidence qualification.

A conclusion without a supporting evidence path or an explicit assumption is not validation-ready.

## Assessment Boundaries

SEC filings can support historical accounting observations, disclosed commitments, governance disclosures and management-reported operating information. SEC data alone cannot establish asset condition, realizable liquidation proceeds, replacement cost, maintenance-versus-growth capex, sustainable normalized earnings, market share, customer retention, pricing power or franchise durability. Those require analyst judgment or separately sourced external evidence.

A 13D/G search hit remains a candidate until the filing's subject issuer, security class, CUSIP and reporting persons are verified. A 13F position remains a CUSIP-filtered dataset observation, not proof of beneficial ownership. An empty topic or missing archive is a collection state, not a negative business finding.

## Acceptance Criteria

- Every finding can be traced to source evidence, a reproducible calculation, an explicit analyst assumption or a clearly stated external-data requirement.
- Source scope, coverage warnings, truncation and unresolved candidate associations remain visible.
- Conflicting observations are presented for adjudication; no silent precedence rule is applied.
- Deterministic calculations use Decimal and have boundary, failure and regression tests.
- The same source snapshot and assumptions reproduce the same result.
- SEC collection pacing and the repository's import-layer contracts remain intact.
- Reports state what is unknown and avoid unsupported certainty.
