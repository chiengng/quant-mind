# Greenwald automation task register

Baseline at plan creation: 89c1d32ca7dbc6e5f3a7176421f5d26ed36dcc62
Current master: 9ba578d55645f580dd552e56a9fe2fb42c0fe674
Last reconciled: 2026-12-25
Rule: This file is the coordination ledger. Update it in the same PR as code. A task without an owner and exact file scope is not active.

| ID | Work item | Status | Owner / branch | File scope | Acceptance / dependency |
|---|---|---|---|---|---|
| G-AUTO-01 | Bounded live E2E for full collect_sec_greenwald_research orchestration | Done | PR #267 merged as 0fab8612e885ffdfa1287f776e102123567307bd | scripts/verify_sec_greenwald_research_e2e.py; .github/workflows/e2e.yml; quantmind/preprocess/sec_financial_statement_notes.py; tests/preprocess/test_sec_financial_statement_notes.py | Verify issuer identity, source families, hashes, scopes, coverage, warnings, dossier/readiness and review-bundle linkage; SEC requests sequential; no issuer valuation inputs |
| G-AUTO-02 | Implement reusable research-case/run manifest and deterministic serializer | Done | PR #272 merged as 9ba578d55645f580dd552e56a9fe2fb42c0fe674 | quantmind/knowledge/greenwald_research_case.py; quantmind/knowledge/__init__.py; tests/knowledge/test_greenwald_research_case.py; docs/engineering/greenwald-task-register.md | Implemented in PR #272: versioned Pydantic manifest, canonical JSON/SHA-256, source-family states, evidence/assumption/requirement references, artifact hashes, validation report, unresolved issues and separate market observations; exact Decimal/date round-trip, issuer/cutoff and provenance tests passed. Pin issuer/cutoff/period/basis, source snapshot, selected evidence, assumptions, outputs, validation and unresolved items; stable replay; do not reuse hard-coded KO inputs or duplicate existing models. |
| G-AUTO-03 | Integrate cross-artifact validator into case assembly/report | In progress | Current implementation session / feat/greenwald-case-assembly-v2 | quantmind/flows/greenwald_case_assembly.py; quantmind/flows/__init__.py; quantmind/knowledge/greenwald_research_case.py; quantmind/knowledge/greenwald_validation.py; tests/flows/test_greenwald_case_assembly.py; tests/knowledge/test_greenwald_research_case.py | Accept SEC bundle, reviewed evidence/assumptions and supplied artifacts; call build_greenwald_validation_report; assemble the case manifest with source lineage, warnings and unknown/conflict/not-comparable states; no auto-selection or duplicate validation. |
| G-AUTO-04 | Provider-neutral external evidence and market-data adapters | Blocked: provider/scope approval | Unclaimed | New provider adapter modules only after interface/spec approval | Source licensing/access, identifiers, timestamp, currency/unit, provenance and fixture contract must be approved first |
| G-AUTO-05 | Versioned persistence, export and replay of complete case bundle | In progress | Current implementation session / feat/greenwald-case-bundle-export-v1 | quantmind/knowledge/greenwald_case_bundle.py; tests/knowledge/test_greenwald_case_bundle.py; docs/engineering/greenwald-task-register.md | Build a versioned portable JSON archive around GreenwaldResearchCase.canonical_json/content_sha256; atomic export, strict import/integrity verification, schema-version rejection and exact round-trip. Keep raw SEC files in immutable source archive and reference by existing hashes; do not extend LocalKnowledgeLibrary without a demonstrated retrieval requirement. |
| G-AUTO-06 | CI/E2E path-filter and operational acceptance audit | Done | Verified on PR #267 tested head c8b32b9a1167e21c9ff53b3237f5f701cc187851 | .github/workflows/e2e.yml and SEC verification scripts | PR-title, CI and SEC E2E passed on exact head; workflow supports PR/push/manual/daily schedule; SEC_USER_AGENT available; workflow-file edits conservatively trigger all component E2Es. |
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

G-AUTO-03 case-assembly integration is active on feat/greenwald-case-assembly-v2. G-AUTO-05 portable export/replay is active on feat/greenwald-case-bundle-export-v1. These tasks have disjoint code/test file scopes.

| G-AUTO-03 | Current implementation session | feat/greenwald-case-assembly-v2 | aeb5d027d331ff9ff04106af1444df56a28150e3 | quantmind/flows/greenwald_case_assembly.py; quantmind/flows/__init__.py; quantmind/knowledge/greenwald_research_case.py; quantmind/knowledge/greenwald_validation.py; tests/flows/test_greenwald_case_assembly.py; tests/knowledge/test_greenwald_research_case.py; docs/engineering/greenwald-task-register.md | 2026-12-25 | Rebased after PR #273 merged; integrate validator with explicit source scopes and reviewed case inputs; no issuer selection or accounting judgments |

| G-AUTO-05 | Current implementation session | feat/greenwald-case-bundle-export-v1 | f73dde93581bb5a93607c6d0689a1af784fab05b | quantmind/knowledge/greenwald_case_bundle.py; tests/knowledge/test_greenwald_case_bundle.py; docs/engineering/greenwald-task-register.md | 2026-12-25 | Implement portable archive envelope, atomic file export/import, integrity verification and replay tests using the merged manifest contract; no source files copied or invented |

## Update protocol

For every task, record current state and owner; branch and base SHA; exact files exclusively owned; last commit SHA and PR number/URL; exact PR head SHA checked; required CI, PR-title and relevant E2E outcomes; failing job/step and demonstrated correction; merge commit SHA or explicit reason not merged; remaining acceptance criteria and blockers.

Do not mark a task Done because code was written or a workflow was merely started. Done means merged code plus passing acceptance checks on the merged commit.
