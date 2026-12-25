# Greenwald automation task register

Baseline: master 89c1d32ca7dbc6e5f3a7176421f5d26ed36dcc62
Last reconciled: 2026-12-25
Rule: This file is the coordination ledger. Update it in the same PR as code. A task without an owner and exact file scope is not active.

| ID | Work item | Status | Owner / branch | File scope | Acceptance / dependency |
|---|---|---|---|---|---|
| G-AUTO-01 | Bounded live E2E for full collect_sec_greenwald_research orchestration | In progress | Current implementation session / feat/greenwald-full-flow-e2e-v1 | scripts/verify_sec_greenwald_research_e2e.py; .github/workflows/e2e.yml; quantmind/preprocess/sec_financial_statement_notes.py; tests/preprocess/test_sec_financial_statement_notes.py | Verify issuer identity, source families, hashes, scopes, coverage, warnings, dossier/readiness and review-bundle linkage; SEC requests sequential; no issuer valuation inputs |
| G-AUTO-02 | Audit and implement reusable research-case/run manifest | Needs design audit | Unclaimed | Existing KO case is issuer-specific; audit quantmind/knowledge/greenwald*.py, flow outputs and serialization contracts; reserve new module only if needed | Pin issuer/cutoff/period/basis, source snapshot, selected evidence, assumptions, outputs, validation and unresolved items; stable replay; do not reuse hard-coded KO inputs or duplicate existing models. |
| G-AUTO-03 | Integrate existing cross-artifact validator into a reusable case/report workflow | Needs integration audit | Unclaimed | Existing quantmind/knowledge/greenwald_validation.py and tests/knowledge/test_greenwald_validation.py; new integration only if gap demonstrated | Validator already checks company/cutoff/period/unit/share basis/preferred claims/NAV/currency; do not duplicate it. Verify integration and lineage reporting. |
| G-AUTO-04 | Provider-neutral external evidence and market-data adapters | Blocked: provider/scope approval | Unclaimed | New provider adapter modules only after interface/spec approval | Source licensing/access, identifiers, timestamp, currency/unit, provenance and fixture contract must be approved first |
| G-AUTO-05 | Versioned persistence, export and replay of complete case bundle | Needs design audit | Unclaimed | LocalKnowledgeLibrary currently supports canonical BaseKnowledge and paper artifacts, not the complete Greenwald bundle; audit serialization needs first | Stable content hashes, schema version, immutable source lineage, round-trip and replay tests |
| G-AUTO-06 | CI/E2E path-filter and operational acceptance audit | Ready | Unclaimed | .github/workflows/e2e.yml, .github/workflows/ci.yml, relevant verification scripts | Verify relevant files trigger checks; exact-head runs and documented SEC secret requirements; no unrelated workflow regressions |
| G-AUTO-07 | Documentation and coordination maintenance | In progress | Current implementation session / docs/greenwald-automation-roadmap-v1 | Three coordination docs and AGENTS.md | Merge canonical plan and require agents to consult/update it |

## Historical activity and baseline evidence

- Baseline master: 89c1d32ca7dbc6e5f3a7176421f5d26ed36dcc62.
- PR #231 merged as dd4657a7a8445784e4a2c2d21e87dfbef5e66027.
- PR #232 merged as 89c1d32ca7dbc6e5f3a7176421f5d26ed36dcc62.
- PRs #264 and #265 were closed without merge after their proposed non-finite Decimal guards proved redundant with existing Pydantic Decimal validation. Do not reopen or duplicate that work without new failing evidence.
- PR #267's first full-flow E2E attempt failed because the current SEC Financial Statement and Notes archive uses .tsv table member names while the parser accepted only .txt. The parser now accepts both .txt and .tsv with a regression test; the exact head is under test. An earlier date-bound workaround was removed after confirming the SEC's published archive is a completed November 2026 monthly set.
- Existing offline orchestration coverage: tests/flows/test_sec_greenwald_research.py.
- Existing live SEC smoke entrypoint: scripts/verify_sec_edgar_e2e.py.
- Existing workflow: .github/workflows/e2e.yml; current SEC E2E component job is named sec-edgar. Confirm actual path filters and check runs when implementing G-AUTO-01/G-AUTO-06.
- Existing first valuation readiness, runbook and input ledger docs are canonical for human evidence/decision gates; do not duplicate them.

## Active work claims

G-AUTO-01 is active in PR #267; G-AUTO-07 is active in PR #266. No other implementation task is claimed.

| Task ID | Agent / instance | Branch | Start SHA | Owned files | Started | Last update |
|---|---|---|---|---|---|---|
| G-AUTO-01 | Current implementation session | feat/greenwald-full-flow-e2e-v1 | 89c1d32ca7dbc6e5f3a7176421f5d26ed36dcc62 | scripts/verify_sec_greenwald_research_e2e.py; .github/workflows/e2e.yml | 2026-12-25 | PR #267; current head 2594b84343f4322072443c29ecb9f9eed2bf5f3e; CI and SEC E2E rerunning after adding support for SEC Notes .tsv archive members; PR-title check to refresh |
| G-AUTO-07 | Current implementation session | docs/greenwald-automation-roadmap-v1 | 89c1d32ca7dbc6e5f3a7176421f5d26ed36dcc62 | docs/engineering/greenwald-automation-roadmap.md; docs/engineering/greenwald-task-register.md; docs/engineering/agent-handover.md; AGENTS.md | 2026-12-25 | PR #266; current head bd4ba761e01717f53af7e334350ffb646ec311a8; CI running |

## Update protocol

For every task, record current state and owner; branch and base SHA; exact files exclusively owned; last commit SHA and PR number/URL; exact PR head SHA checked; required CI, PR-title and relevant E2E outcomes; failing job/step and demonstrated correction; merge commit SHA or explicit reason not merged; remaining acceptance criteria and blockers.

Do not mark a task Done because code was written or a workflow was merely started. Done means merged code plus passing acceptance checks on the merged commit.
