# Agent handover: Greenwald automation

Read this before starting work. This file is intentionally short and points to canonical contracts rather than copying them.

## Canonical coordination documents

1. Repository rules: ../../AGENTS.md
2. Automation roadmap: greenwald-automation-roadmap.md
3. Live task register: greenwald-task-register.md
4. First valuation readiness: ../greenwald_first_valuation_readiness.md
5. First valuation runbook: ../greenwald_first_valuation_runbook.md
6. Input ledger template: ../greenwald_input_ledger_template.md

## Baseline state

- Default branch: master
- Baseline commit at plan creation: 89c1d32ca7dbc6e5f3a7176421f5d26ed36dcc62
- Current master after roadmap merge: e0af65ba65621611faa463e4a073d0cce9ce3201
- At baseline there were no open PRs/issues. PR #266 (roadmap/task register) merged as e0af65ba65621611faa463e4a073d0cce9ce3201. PR #267 (bounded unified Greenwald SEC E2E) remains open.
- PR #231 and #232 are merged. PR #264 and #265 are closed without merge; their non-finite Decimal checks duplicated existing Pydantic behavior.
- Core SEC collectors, unified Greenwald flow, evidence indexes, valuation primitives and offline tests exist.
- The full live SEC E2E script previously exercised individual SEC collectors/dataset discovery. PR #267 adds a bounded full unified-flow run. Its first attempt exposed an archive-format compatibility gap: SEC Notes ZIP tables use .tsv names, while the parser accepted only .txt. PR #267 adds .tsv support and regression coverage. Its next run exposed a >131072-character SEC TXT field; a bounded 10 MB parser limit and regression test are now added. Current head c8b32b9a1167e21c9ff53b3237f5f701cc187851 is under CI/E2E; import ordering from the previous CI failure has been corrected. Refresh PR-title verification after the head stabilizes. Check the task register before acting.
- Cross-artifact validation already exists in quantmind/knowledge/greenwald_validation.py with tests; audit integration rather than rebuilding the validator.
- The KO case example is issuer-specific and hard-coded; do not treat it as a generic manifest or copy its issuer inputs.
- LocalKnowledgeLibrary currently persists canonical BaseKnowledge and paper artifacts, not a complete Greenwald research bundle.

Recheck master, open PRs, workflows and the task register before acting; this snapshot becomes stale as soon as another change merges.

## Safe parallel work

- Claim one task ID in the task register before editing.
- Use separate branches and disjoint file scopes for parallel work.
- Do not let two agents edit the same file or workflow concurrently.
- SEC network calls within a single run remain sequential to respect the shared request pacing clock.
- Offline audits, isolated unit tests and docs can proceed in parallel.
- Keep shared issuer, cutoff, period, currency and share-count conventions aligned across downstream artifacts.

## Non-negotiable evidence rules

- Never invent issuer facts, valuation inputs, source references or analyst assumptions.
- Preserve source provenance and issuer scope.
- Do not compare unlike periods, units, dimensions, currencies or share-count scales.
- Keep reported, amended, derived and analyst-adjusted values distinct.
- Unknown, unavailable, uncollected and unresolved are not zero.
- Do not silently select an authoritative filing or make accounting judgments.
- Keep later market-price observations separate from the valuation information cutoff.

## Completion reporting

When handing work to another instance, update the task register and report the exact branch, commit SHA, PR URL/number, exact tested head SHA, each required check conclusion, merge commit SHA if merged, and remaining work. A running check is not a pass. Never merge unless all required checks pass on the current exact head and GitHub reports mergeable.
