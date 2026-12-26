# Greenwald automation implementation roadmap

Status snapshot: 2026-12-26
Latest completed implementation: PR #293 (live SEC-to-case-report replay), merge commit 9d57c9504b219842e52342f806f6dde3fd9bdcc6.
Baseline: master at 89c1d32ca7dbc6e5f3a7176421f5d26ed36dcc62
Current master after PR #293 (live SEC replay), PR #294 (provider shortlist documentation) and PR #295 (completion reconciliation): 20c15dc97a5808aa948f4b68e154b6bbd8d9b961
Scope: automatable engineering for a reproducible, auditable Greenwald research and valuation pipeline. This is not a company valuation or authorization to select issuer inputs.

This is the durable coordination record for all coding agents and ChatGPT instances. The task register is the live source of task ownership and status. Update it in the same PR as implementation changes. Do not rely on chat history as the project tracker.

## Definition of done

The automatable implementation is complete when a user can provide an explicitly approved issuer identity, valuation information cutoff and reviewed input ledger, then run a deterministic, auditable pipeline that:

1. Collects bounded SEC evidence while respecting SEC request pacing.
2. Preserves source provenance, issuer scope, accession/form/date, hashes, concepts, dimensions, periods and units.
3. Builds unified evidence indexes, coverage diagnostics, readiness and conflict/comparability reports.
4. Accepts only explicitly selected facts and documented assumptions; never silently chooses a filing or fills an unknown with zero.
5. Validates issuer, cutoff, period, currency, unit, dimension and share-count comparability.
6. Calculates the implemented NAV, EPV, franchise/scenario and margin-of-safety outputs without inventing inputs or making accounting judgments.
7. Produces a reproducible case bundle and report linking every number to evidence or a named assumption.
8. Runs deterministic offline verification and bounded, explicitly configured live SEC E2E checks.

This is an auditable research workbench, not an autonomous accounting adjudicator or investment decision-maker.

## Baseline: implemented capabilities

The following capabilities have corresponding code and tests on the baseline. Their existence does not imply that one complete production run has been verified.

| Capability | Main implementation | Baseline assessment |
|---|---|---|
| SEC issuer submissions and Company Facts | quantmind/flows/sec_edgar.py; quantmind/preprocess/sec_edgar.py | Implemented; bounded collectors |
| Financial statement and notes datasets | sec_financial_statement_notes.py | Implemented; source archive evidence retained |
| Filing archives, narrative, tables and footnotes | sec_filing_archive.py; sec_filing_narratives.py; sec_filing_tables.py | Implemented; extraction limits remain visible |
| Inline/native XBRL and taxonomy | sec_inline_xbrl.py; sec_xbrl_instance.py; sec_taxonomy.py | Implemented; custom concepts/dimensions need review |
| Ownership search, insider and optional 13F | sec_ownership_search.py; sec_ownership_datasets.py | Implemented; 13F requires caller-supplied CUSIP crosswalk |
| Unified Greenwald orchestration and evidence indexes | quantmind/flows/sec_greenwald_research.py | Implemented; network collection intentionally sequential |
| Coverage, dossier, readiness and unified metric review | sec_evidence_coverage.py; sec_greenwald_dossier.py; sec_greenwald_readiness.py and review modules | Implemented; discovery labels are not accounting conclusions |
| Evidence comparison | quantmind/knowledge/greenwald_evidence_comparison.py | Implemented; human adjudication remains required |
| Accounting normalization and asset/earnings bridges | greenwald.py; greenwald_asset_valuation.py; greenwald_valuation.py | Typed models/calculations implemented; inputs and judgments remain human supplied |
| Franchise, scenarios, growth fade and margin of safety | greenwald_franchise_value.py; greenwald_scenarios.py; greenwald_growth_fade.py; greenwald_margin_of_safety.py | Calculation primitives implemented; evidence and assumptions remain required |
| Criterion validation | quantmind/knowledge/greenwald_validation.py | Conservative validation implemented; does not determine that an investment criterion is satisfied |
| Versioned research-case manifest and deterministic serialization | quantmind/knowledge/greenwald_research_case.py | Implemented in PR #272; packages source snapshot hashes, evidence/assumption refs, artifact refs, validation report, unresolved states and market observations |

Detailed evidence readiness and the first-valuation process remain in docs/greenwald_first_valuation_readiness.md, docs/greenwald_first_valuation_runbook.md and docs/greenwald_input_ledger_template.md.

## Remaining automatable work

The item-by-item tracker is greenwald-task-register.md.

### 1. End-to-end orchestration verification — completed
PR #267 added scripts/verify_sec_greenwald_research_e2e.py and wired it into the SEC E2E job. On exact tested head c8b32b9a1167e21c9ff53b3237f5f701cc187851, the live run passed: 9 scoped source families, 67 source records with hashes, 7676 dossier records, 659 unified observations and 2497 comparisons. It verifies issuer consistency, record bounds, coverage snapshot, dossier/readiness and review-bundle linkage. The existing AAPL smoke fixture is used only for source-pipeline testing; no valuation inputs are generated. Warnings remain visible and are not auto-resolved.

### 2. Versioned research-case manifest and deterministic serialization — completed
PR #270 established the contract and PR #272 implemented `GreenwaldResearchCase` in quantmind/knowledge/greenwald_research_case.py. It records issuer/cutoff/period/basis, immutable SEC snapshot and source-manifest hashes, source-family collection states, reviewed evidence and assumptions, external requirements, calculation-artifact references, the existing validation report, unresolved states and separately timestamped market observations. Canonical JSON and SHA-256 content hashing are implemented with exact Decimal/date round-trip and issuer/cutoff/provenance regression tests. No persistence adapter or issuer valuation inputs were added.

### 3. Reproducible case assembly and cross-artifact report integration
PR #275 completed this integration. `assemble_greenwald_research_case` reuses the existing validation report and carries the reviewed issuer/cutoff/period basis, source snapshot and family states, selected evidence and assumptions, typed artifact references, warnings and unresolved states into the canonical case manifest. Exact-head CI, PR-title and bounded SEC EDGAR E2E passed on tested head `f73dde93581bb5a93607c6d0689a1af784fab05b`; merge commit `65b1019be1bbc2119c792058d4511d0fa4ca9ad2`. No issuer-specific KO values are promoted into defaults.

### 4. External evidence and market-data adapters
The user reports Yahoo itself granted express automated-collection permission by email. PR #297 is merged: optional Yahoo daily-history acquisition and initial canonical mapping are implemented. Dependent draft PR #298 carries exchange timezone, dividends and split ratios through both canonical observation models, validates malformed metadata/action values, and renders complete market provenance in the deterministic case report. Dependent draft PR #299 adds verified case-archive append orchestration, idempotency/conflict handling, explicit issuer/symbol/date/basis CLI gates, and offline archive-to-report replay tests. Daily history is implemented; intraday quote snapshots are not. Exact-head CI for the latest #298/#299 heads, permission-scope verification, bounded live smoke, Google Sheets cross-check, final end-to-end refactor and archived-case compatibility remain pending. Keep the email private and verify its scope covers the access method, personal research, requested markets/date ranges and local retention before routine rollout. Google Finance remains manual/Sheets cross-check; EODHD/Tiingo/Alpha Vantage remain unapproved. Market prices, asset replacement evidence, customer/product/industry economics and capex corroboration must not be fabricated or acquired from an unapproved source.

### 5. Packaging, persistence and replay — portable typed case bundle completed
PR #277 adds the versioned portable JSON archive envelope around the canonical Greenwald case manifest, with atomic export/import, manifest SHA-256 verification, canonical-form enforcement and unsupported-version rejection. PR #279 extends archive format 1.1 to embed only caller-supplied typed valuation/review artifacts referenced by the manifest. It verifies artifact payload hashes, exact reference coverage, artifact type, issuer identity where present, reporting period, currency, monetary/share units, and evidence/assumption lineage. Existing 1.0 manifest-only archives remain readable. Tests cover exact Decimal/date/timestamp/unknown-state round-trip, tampering, unsupported versions, missing/mismatched references and typed artifact replay. Raw SEC files remain in the immutable source archive and are referenced by their source snapshot/manifest/artifact hashes. Dedicated SQLite persistence is deliberately deferred: `LocalKnowledgeLibrary` is scoped to canonical `BaseKnowledge` and paper artifacts, and no separate case-query requirement has been demonstrated. Revisit only when a concrete retrieval/query requirement exists.

### 6. CI and operational acceptance — baseline verified
PR #267 verified exact-head CI, PR-title and SEC E2E checks. The workflow supports pull requests, pushes to configured branches, workflow_dispatch and a daily schedule. The full-flow script and SEC Notes parser/test paths are included in the SEC path filter, and the SEC_USER_AGENT secret is configured. The workflow file itself appears in each component filter, so workflow edits conservatively trigger all E2E component jobs; this is safe but may be optimized later. Continue to require exact-head checks and mergeability for every future PR.

### 7. Deterministic reporting and command-line replay

PR #283 completed deterministic Markdown rendering from the verified typed case bundle. It preserves issuer/cutoff/period/units, source provenance and collection states, evidence and assumptions, validation findings, unresolved states, market observations and typed artifact lineage without calculations or accounting judgments. Tested head `681cdc118aa66db20554eb1933839a4a2bb2b613`; merge commit `1fbb6e8fee6d2ef7db9672fb2405df738151c8d4`.

PR #284 completed the verified report CLI (tested head `b107d66fb74f2b265dbfb92b7efef911a1cbecf8`; merge commit `8b14d8ad17d6d7d41db8047e98280d55e1d8ad84`). PR #288 completed duplicate assumption-name rejection (tested head `f83600862d296f89ea0aebc9939510bf8d64a8fd`; merge commit `4cd6451aa8c480ba7893c013ef3495cb998535c`). PR #289 completed the bundle-to-report integration test (tested head `5856bea9c3da4ac54e006d09ee261a6696d1a59d`; merge commit `28c8564f8ca93450eab103c44e8bc54c3af472dd`), proving not-collected source counts remain unknown through the real CLI. PR #291 completed full SEC-case assembly-to-report integration (tested head `2167eef5bd9c688dae8d7ba608c714a7e0ab0276`; merge commit `6319837742950aefc6e2ac96b8888646bfdcf3eb`). The offline integration test proves source warnings and source URLs survive, a collected zero remains zero, and not-collected records remain unknown. The task register records exact branch ownership and check outcomes.

### 8. Documentation and agent coordination
Keep this roadmap, task register and handover current. Update status only with a commit, PR, test result or explicit blocker. Keep implementation details in canonical component docs rather than duplicating contracts here.

## Parallelization rules

- Parallelize independent offline audits, docs, isolated test suites and changes in disjoint files.
- One active task/branch owns a given source file. Do not have separate agents edit the same file concurrently.
- SEC HTTP acquisition is sequential within a research run because clients share a pacing clock. Do not parallelize SEC network calls.
- After an immutable evidence snapshot exists, independent analysis of asset evidence, earnings normalization and external industry evidence can proceed in parallel, provided all work shares the same issuer, cutoff, period, currency and share-count basis.
- Cross-cutting case assembly starts after contracts are audited; avoid speculative duplicate models.
- Every task declares owned files, dependencies, acceptance tests and status in the task register before coding.

## Data and accounting invariants

1. Preserve issuer scope and legal identity; never mix parent, subsidiary, filer or reporting-person records without an explicit relationship.
2. Preserve source URL, retrieval time, source hash, accession, form, filing date and source locator.
3. Compare only compatible concepts, dimensions, periods, units, currencies and share-count scales. Otherwise report not comparable.
4. Distinguish as-filed values, amended values, derived values and analyst adjustments.
5. Missing, unavailable, uncollected, unresolved and not applicable are distinct states. Unknown is never zero.
6. Keep assumptions explicit, named, dated, scoped and justified. Do not infer issuer inputs from examples or defaults.
7. Do not make accounting judgments, silently select authoritative filings, or automatically classify expenses as non-recurring.
8. Keep valuation cutoff separate from any later market-price observation.
9. Treat topic matches, unusual-item leads, capex-intent leads and ownership search hits as discovery evidence, not conclusions.

## How agents use this roadmap

1. Read AGENTS.md and the relevant context page.
2. Read greenwald-task-register.md and agent-handover.md.
3. Claim one task by adding agent/instance identifier, branch, owned files and start commit to the register.
4. Confirm no other active task owns those files.
5. Implement the smallest demonstrated gap and add focused tests.
6. Update the register with commit, PR, exact head SHA, check outcomes and remaining work.
7. Release file ownership when the PR is merged or task explicitly abandoned.

## Status vocabulary

- Implemented: code and focused tests exist on baseline.
- Needs integration verification: components exist, but end-to-end contract is not demonstrated.
- Ready: specified and safe to implement.
- In progress: owner, branch and exact file scope are recorded.
- Blocked: concrete dependency or human decision is recorded.
- Human-gated: code can validate supplied inputs, but cannot make the underlying judgment.
- Done: acceptance criteria pass on the merged commit.


### 9. Live SEC-to-report replay verification — completed

G-AUTO-14 was completed in PR #293 (tested head
`452d53b80e161aa180ed7c7d6c5cbcb2d25f3546`; merge commit
`9d57c9504b219842e52342f806f6dde3fd9bdcc6`). The bounded, sequential SEC
collection E2E now continues through case assembly, portable archive export
and the real hash-pinned report CLI. Its temporary smoke artifact records
collection provenance and source-family states only; it contains no selected
evidence, analyst assumptions, typed valuation artifacts or investment
conclusions. Exact-head offline CI #1765, PR-title #51912234270 and live SEC
E2E #892 passed. SEC acquisition remains sequential.
