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
- Current master after typed case-artifact bundle merge: 89acd2958c881ac91ad26738e8f196f2bcdd9af4
- At baseline there were no open PRs/issues. PR #266 (roadmap/task register) merged as e0af65ba65621611faa463e4a073d0cce9ce3201. PR #267 (bounded unified Greenwald SEC E2E) merged as 0fab8612e885ffdfa1287f776e102123567307bd.
- PR #231 and #232 are merged. PR #264 and #265 are closed without merge; their non-finite Decimal checks duplicated existing Pydantic behavior.
- Core SEC collectors, unified Greenwald flow, evidence indexes, valuation primitives and offline tests exist.
- The full live SEC E2E script previously exercised individual SEC collectors/dataset discovery. PR #267 adds a bounded full unified-flow run. Its first attempt exposed an archive-format compatibility gap: SEC Notes ZIP tables use .tsv names, while the parser accepted only .txt. PR #267 merged after exact-head CI, PR-title and SEC EDGAR E2E passed. The live unified flow verified 9 scoped source families, 67 source records with hashes, 7676 dossier records, 659 unified observations and 2497 comparisons. It exposed and fixed .tsv member support and a bounded 10 MB CSV field size for long TXT blocks. The AAPL issuer is only the existing SEC smoke fixture; no valuation inputs were created. The case-bundle design is merged in PR #270 and the versioned manifest/serializer is implemented in PR #272. G-AUTO-02 (manifest), G-AUTO-03 (validator/case assembly), G-AUTO-05 (portable case-manifest export/replay) and G-AUTO-08 (typed calculation-artifact packaging) are Done. PR #275 merged as 65b1019be1bbc2119c792058d4511d0fa4ca9ad2 after exact-head CI, PR-title and SEC EDGAR E2E passed. PR #297 merged as fc45f5f8c4d604244d1be60f071706e414e7ff4a, PR #298 as a326776209133f85d9fdc468bc553fb24b601114, PR #299 as 6c6c0b59e50f1089e1de3598220bd67d93c2fb39, and PR #300 as 092da6b34f875e48692ee524d72636132afdf46d. Yahoo daily-history acquisition, canonical observations retaining both Close series, explicit price-basis validation, corporate-action/timezone provenance, deterministic report rendering, verified case-bundle append/replay, shared mapping refactor and legacy archive-hash compatibility are implemented. PR #299 exact-head CI passed (run 51938484907); PR #300 exact-head CI passed (run 51939483720); PR #298 CI passed (run 51938181194); bounded SEC E2E passed on earlier PR #298 head (run 51936629825). The user reports Yahoo itself granted express automated-collection permission by email; keep the email private and verify scope for yfinance access, private research, markets/date ranges, request limits and local retention before any live smoke. Google Finance is manual/Sheets cross-check only. Intraday quote snapshots are not implemented. No alternate provider is approved. Remaining: permission-scope verification, bounded live smoke and Google Sheets cross-check. See docs/engineering/greenwald-market-data-design.md. Archive format 1.1 now includes caller-supplied typed calculation/review payloads with reference/hash and evidence/assumption lineage validation. Check the task register before acting.
- Cross-artifact validation already exists in quantmind/knowledge/greenwald_validation.py with tests; audit integration rather than rebuilding the validator.
- The KO case example is issuer-specific and hard-coded; do not treat it as a generic manifest or copy its issuer inputs.
- A portable versioned Greenwald case-bundle archive now supports atomic export/import and SHA-256 verification. LocalKnowledgeLibrary still persists canonical BaseKnowledge and paper artifacts only; dedicated SQLite case storage is deferred until an actual retrieval/query requirement is approved.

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
