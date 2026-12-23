# Context Map

## Quick Summary

- **Purpose**: The navigation index for `contexts/`. Before reading or writing anything under `contexts/`, start here to find the one page a task needs.
- **Read when**: Beginning any repository, design, or library-usage task, or adding a new `contexts/` page (register it in the map below and in its area index).
- **Load next**: Pick the single route in [Where to Start](#where-to-start); then open only that page and follow its `Load next` line.
- **Status**: Current. `AGENTS.md` (imported by `CLAUDE.md`) points here as the first read for `contexts/` work.

## Contents

- [Directory Map](#directory-map)
- [Where to Start](#where-to-start)

## Directory Map

```
contexts/
├── CONTEXT_MAP.md              ← you are here: the navigation index
├── README.md                   ← routing entry point (dev / usage / design)
├── design/                     ← accepted design decisions and planned behavior
│   ├── README.md               ← design index
│   ├── positioning.md          ← canonical positioning: workbench, V1/V2, eval
│   ├── flow/
│   │   ├── paper.md            ← source-first Paper Flow V1
│   │   └── news.md             ← news collection design and behavior
│   ├── knowledge/paper.md      ← Paper source and artifact models
│   ├── knowledge/greenwald.md  ← Greenwald asset and EPV domain models
│   ├── knowledge/greenwald_validation.md ← Greenwald evidence-to-validation architecture
│   ├── library/local.md        ← LocalKnowledgeLibrary storage and retrieval
│   ├── mind/retrieval.md       ← page-preserving structure tree + agentic retrieval
│   ├── operations/
│   │   ├── etl.md              ← whole-run vs micro-batch ETL execution and observation
│   │   ├── naming.md           ← public operation naming rules
│   │   └── orchestration.md    ← pipelines vs components (altitude)
│   ├── preprocess/pdf.md       ← page-aware ParsedDocument
│   ├── preprocess/sec_research_inputs.md ← SEC evidence index for Greenwald research
│   ├── preprocess/sec_filing_narratives.md ← Narrative section index and SEC evidence locators
│   ├── preprocess/sec_ownership_search.md ← Cross-filer Schedule 13D/G candidate discovery
│   ├── preprocess/sec_filing_coverage.md ← SEC filing form coverage for capital structure and transactions
│   ├── preprocess/sec_unified_financial_evidence.md ← Unified Company Facts, notes and XBRL evidence index
│   ├── preprocess/sec_capital_structure_risk.md ← Source-linked debt, claims and risk discovery leads
│   ├── preprocess/sec_filing_tables.md ← Addressable filing tables, rows, cells and footnotes
│   ├── preprocess/sec_evidence_coverage.md ← Observed filing coverage, archive completeness and refresh diff
│   ├── preprocess/sec_greenwald_dossier.md ← Unified issuer-scoped Greenwald evidence dossier
│   ├── rag/document.md         ← deterministic chunking + BM25
│   └── utils/
│       ├── structured_output.md ← structured-output contract
│       └── usage.md            ← per-run token / time / step usage
├── dev/                        ← contributor and agent development rules
│   ├── README.md               ← dev rule index
│   ├── labels.md               ← issue / PR label taxonomy
│   ├── github-writing.md       ← GitHub prose style (no hard-wrap)
│   └── harness-engineering.md  ← enforcement layers, hooks, rules, alignment
└── usage/
    └── README.md               ← using QuantMind as a library
```

## Where to Start

| I want to | Open |
|---|---|
| Understand the whole `contexts/` layout | the [Directory Map](#directory-map) above |
| Understand what QuantMind is (positioning, V1/V2) | [`design/positioning.md`](design/positioning.md) |
| Develop, fix, test, or review code | [`dev/README.md`](dev/README.md) |
| Use QuantMind as a library | [`usage/README.md`](usage/README.md) |
| Read or change a design decision | [`design/README.md`](design/README.md) |
| Add a hook, rule, or CI gate | [`dev/harness-engineering.md`](dev/harness-engineering.md) |
