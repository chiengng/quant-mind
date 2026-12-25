# Greenwald automation task register

Baseline at plan creation: 89c1d32ca7dbc6e5f3a7176421f5d26ed36dcc62
Current master: 89acd2958c881ac91ad26738e8f196f2bcdd9af4
Last reconciled: 2026-12-25
Rule: This file is the coordination ledger. Update it in the same PR as code. A task without an owner and exact file scope is not active.

| ID | Work item | Status | Owner / branch | File scope | Acceptance / dependency |
|---|---|---|---|---|---|
| G-AUTO-01 | Bounded live E2E for full collect_sec_greenwald_research orchestration | Done | PR #267 merged as 0fab8612e885ffdfa1287f776e102123567307bd | scripts/verify_sec_greenwald_research_e2e.py; .github/workflows/e2e.yml; quantmind/preprocess/sec_financial_statement_notes.py; tests/preprocess/test_sec_financial_statement_notes.py | Verify issuer identity, source families, hashes, scopes, coverage, warnings, dossier/readiness and review-bundle linkage; SEC requests sequential; no issuer valuation inputs |
| G-AUTO-02 | Implement reusable research-case/run manifest and deterministic serializer | Done | PR #272 merged as 9ba578d55645f580dd552e56a9fe2fb42c0fe674 | quantmind/knowledge/greenwald_research_case.py; quantmind/knowledge/__init__.py; tests/knowledge/test_greenwald_research_case.py; docs/engineering/greenwald-task-register.md | Implemented in PR #272: versioned Pydantic manifest, canonical JSON/SHA-256, source-family states, evidence/assumption/requirement references, artifact hashes, validation report, unresolved issues and separate market observations; exact Decimal/date round-trip, issuer/cutoff and provenance tests passed. Pin issuer/cutoff/period/basis, source snapshot, selected evidence, assumptions, outputs, validation and unresolved items; stable replay; do not reuse hard-coded KO inputs or duplicate existing models. |
| G-AUTO-03 | Integrate cross-artifact validator into a reusable case/report | Done | PR #275 merged as 65b1019be1bbc2119c792058d4511d0fa4ca9ad2 | quantmind/flows/greenwald_case_assembly.py; quantmind/flows/__init__.py; quantmind/knowledge/greenwald_research_case.py; quantmind/knowledge/greenwald_validation.py; tests/flows/test_greenwald_case_assembly.py; tests/knowledge/test_greenwald_research_case.py | Reuses the existing validator; preserves SEC scope/provenance and explicit collection states; rejects issuer and source-count mismatches; exact-head CI, PR-title and SEC EDGAR E2E passed on f73dde93581bb5a93607c6d0689a1af784fab05b. |
| G-AUTO-04 | Provider-neutral external evidence and market-data adapters | Blocked: provider/scope approval | Unclaimed | New provider adapter modules only after interface/spec approval | Source licensing/access, identifiers, timestamp, currency/unit, provenance and fixture contract must be approved first |
| G-AUTO-05 | Versioned export and replay of the case manifest | Done | PR #277 merged as 8e6de9d0754268735b795f58d89f04a291e18b3b | quantmind/knowledge/greenwald_case_bundle.py; quantmind/knowledge/__init__.py; tests/knowledge/test_greenwald_case_bundle.py | Portable versioned JSON archive of the canonical case manifest; atomic export/import; canonical manifest SHA-256 integrity check; unsupported-version/noncanonical/tamper rejection; exact Decimal/date/timestamp/unknown-state round-trip. Exact-head CI and PR-title passed on 3565b53d34e6d2362b43ebfc0176f31cc3cfda70. G-AUTO-08 subsequently added caller-supplied typed calculation/review payloads with reference, hash and lineage verification. SQLite case persistence intentionally deferred; raw SEC files remain in immutable source archive and are referenced by hashes. |
| G-AUTO-06 | CI/E2E path-filter and operational acceptance audit | Done | Verified on PR #267 tested head c8b32b9a1167e21c9ff53b3237f5f701cc187851 | .github/workflows/e2e.yml and SEC verification scripts | PR-title, CI and SEC E2E passed on exact head; workflow supports PR/push/manual/daily schedule; SEC_USER_AGENT available; workflow-file edits conservatively trigger all component E2Es. |
| G-AUTO-08 | Package typed valuation/review artifact payloads into a complete replayable case bundle | Done | PR #279 merged as 89acd2958c881ac91ad26738e8f196f2bcdd9af4 | quantmind/knowledge/greenwald_case_bundle.py; quantmind/knowledge/greenwald_research_case.py; quantmind/knowledge/__init__.py; tests/knowledge/test_greenwald_case_bundle.py | Archive format 1.1 embeds caller-supplied typed normalization, asset-value, earnings-power, franchise, scenario, margin-of-safety and evidence-comparison payloads; verifies canonical payload hashes, exact manifest reference coverage, issuer/period/currency/unit/share basis and evidence/assumption lineage. Preserves 1.0 manifest-only import. Exact-head CI and PR-title passed on f6918caaa66b0416e151a463c163a779ab3f8cc2. No calculations or accounting judgments; raw SEC files remain immutable external references. |
| G-AUTO-07 | Initial roadmap, task register, handover and AGENTS coordination rules | Done | PR #266 merged as e0af65ba65621611faa463e4a073d0cce9ce3201 | docs/engineering/greenwald-automation-roadmap.md; docs/engineering/greenwald-task-register.md; docs/engineering/agent-handover.md; AGENTS.md | Initial coordination system merged; keep the task register current in future implementation PRs |

## Historical activity and baseline evidence

- Baseline master: 89c1d32ca7dbc6e5f3a7176421f5d26ed36dcc62.
- PR #231 merged as dd4657a7a8445784e4a2c2d21e87dfbef5e66027.
- PR #232 merged as 89c1d32ca7dbc6e5f3a7176421f5d26ed36dcc62.
- PRs #264 and #265 were closed without merge after their proposed non-finite Decimal guards proved redundant with existing Pydantic Decimal validation. Do not reopen or duplicate that work without new failing evidence.
- PR #267 E2E findings: (1) SEC Notes archives use .tsv table members, so parser support for both .txt and .tsv was added with regression coverage; (2) a live TXT row exceeded Python csv's default 131072-character field limit, so parsing now applies a bounded 10 MB field limit under a lock and restores the previous process-global limit, with a 150000-character regression test. PR #267 merged as 0fab8612e885ffdfa1287f776e102123567307bd from tested head c8b32b9a1167e21c9ff53b3237f5f701cc187851. Exact-head CI, PR-title and SEC EDGAR E2E all passed. Live result: 9 scoped source families, 67 hashed source records, 7676 dossier records, 659 unified observations, 2497 comparisons and 1950 visible warnings; warning states were retained rather than suppressed. The full-flow test uses the repository's existing AAPL smoke fixture and creates no valuation inputs. An earlier date-bound workaround was removed after confirming the SEC's published archive is a completed November 2026 monthly set.
- PR #270 merged the case-bundle design contract as bcaa7e60af11758f8d587aa35c2566a0a3452356.
- PR #272 implemented the versioned research-case manifest and deterministic JSON/SHA-256 serializer; exact-head CI and PR-title passed, no SEC E2E was relevant. Merge commit: 9ba578d55645f580dd552e56a9fe2fb42c0fe674; tested head: dc920d82a5ac587830d686a37bd92290147a84e8.
- Existing offline orchestration coverage: tests/flows/test_sec_greenwald_research.py.
- Existing live SEC smoke entrypoint: scripts/verify_sec_edgar_e2e.py.
- Existing workflow: .github/workflows/e2e.yml; current SEC E2E component job is named sec-edgar. G-AUTO-06 path/operations audit is complete; workflow-file edits conservatively trigger all component E2Es.
- Existing first valuation readiness, runbook and input ledger docs are canonical for human evidence/decision gates; do not duplicate them.

## Active work claims

G-AUTO-09 deterministic case report rendering is active on feat/greenwald-case-report-v2. G-AUTO-04 remains blocked pending provider/scope approval. Completed tasks: G-AUTO-01, G-AUTO-02, G-AUTO-03, G-AUTO-05, G-AUTO-06, G-AUTO-07 and G-AUTO-08.


- PR #275 merged case assembly as 65b1019be1bbc2119c792058d4511d0fa4ca9ad2 from tested head f73dde93581bb5a93607c6d0689a1af784fab05b; exact-head CI, PR-title and bounded SEC EDGAR E2E passed.
- PR #277 merged portable case-manifest export/replay as 8e6de9d0754268735b795f58d89f04a291e18b3b from tested head 3565b53d34e6d2362b43ebfc0176f31cc3cfda70; exact-head CI and PR-title passed. The archive is versioned canonical JSON with atomic file export/import and case-hash verification; it deliberately references rather than duplicates raw SEC snapshots. The manifest's valuation/review artifacts remain hash references rather than embedded typed payloads; G-AUTO-08 records this remaining bundle-completeness task.



## Update protocol

For every task, record current state and owner; branch and base SHA; exact files exclusively owned; last commit SHA and PR number/URL; exact PR head SHA checked; required CI, PR-title and relevant E2E outcomes; failing job/step and demonstrated correction; merge commit SHA or explicit reason not merged; remaining acceptance criteria and blockers.

Do not mark a task Done because code was written or a workflow was merely started. Done means merged code plus passing acceptance checks on the merged commit.
