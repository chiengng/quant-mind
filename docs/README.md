# QuantMind Component Catalog

- [Unified SEC financial evidence index](greenwald_unified_financial_evidence.md)
- [SEC capital-structure and risk evidence](greenwald_capital_structure_risk.md)
- [SEC filing tables and footnotes](greenwald_filing_tables_footnotes.md)
- [SEC evidence coverage and refresh diagnostics](greenwald_sec_evidence_coverage.md)
- [Unified Greenwald SEC evidence dossier](greenwald_sec_dossier.md)
- [Greenwald SEC evidence readiness](greenwald_sec_readiness.md)
- [Greenwald valuation and criterion-level assessments](greenwald_valuation.md)

This is the discovery index for QuantMind's public operations, supported
sources, examples, design documents, and verification commands. Source-specific
acquisition mechanics remain internal unless they are intentionally documented
as a public preprocessing primitive.

Public callable names follow the
[operation naming contract](../contexts/design/operations/naming.md). The runtime API serves
Python callers; coding-agent guidance lives in the repository development
harness.

## Public Operations

| Operation | Import | Input and config | Result | Example | Design or guide |
|---|---|---|---|---|---|
| Observable whole-run ETL | `quantmind.etl.ETLPipeline` | Three async stage callables; `create_run(source, dry_run=..., config_summary=...)` | Single load result plus local `run.json` / `events.jsonl` with top-level `dry_run` | [Write a local artifact](../examples/etl/local_artifact.py) | [Observable ETL guide](etl.md) |
| Observable micro-batch ETL | `quantmind.etl.BatchETLPipeline` | Async batch producer plus transform/load; `create_run(source, dry_run=..., total_batches=...)` | `BatchRunSummary` plus local batch run records with top-level `dry_run` | [Write batch local artifacts](../examples/etl/batch_local_artifacts.py) | [Observable ETL guide](etl.md) |
| Source-first paper flow | `quantmind.flows.PaperFlow` | `PaperFlow(PaperSemanticCfg)`; `build()`: `PaperInput` | `PaperSemanticResult` | [Persist and search a paper](../examples/flows/paper.py) | [Paper flow design](../contexts/design/flow/paper.md) |
| Paper structure build | `quantmind.flows.PaperFlow` | `PaperFlow(PaperStructureCfg)`; `build()`: `PaperInput` | `PaperStructureTree` (self-contained) | [Build and retrieve](../examples/mind/paper_structure_retrieval.py) | [Structure retrieval design](../contexts/design/mind/retrieval.md) |
| Reasoning-based retrieval (agentic) | `quantmind.mind.AgenticRetriever` | `AgenticRetriever(RetrievalCfg)`; `retrieve()`: one `StructureTree` + question (no library) | `list[RetrievalEvidence]` | [Build and retrieve](../examples/mind/paper_structure_retrieval.py) | [Structure retrieval design](../contexts/design/mind/retrieval.md) |
| Greenwald SEC collection bundle | `quantmind.flows.collect_sec_greenwald_research` | Ticker or CIK; source-specific SEC configs, explicit official archive URLs, date/form scopes and optional CUSIPs for 13F | Raw SEC collections plus unified financial evidence, filing narratives, tables/footnotes, capital-risk leads, ownership datasets, coverage report and Greenwald dossier | [Collect a Greenwald SEC evidence bundle](../examples/flows/sec_greenwald_research.py) | [Greenwald SEC dossier](greenwald_sec_dossier.md) |
| SEC financial collection | `quantmind.flows.collect_sec_financials` | Ticker or CIK; `SecFinancialsCfg` with contact User-Agent and optional date/form filters | `SecFinancials` with filings, Decimal facts, normalized US-GAAP metrics, source hashes and warnings | [Collect SEC financials](../examples/flows/collect_sec_financials.py) | [SEC EDGAR guide](sec_edgar.md) |
| SEC financial statement and notes | `quantmind.flows.collect_sec_financial_statement_notes` | Ticker or CIK; explicit official SEC period archive URLs and bounded form/date/row filters | Eight issuer-filtered as-filed tables (NUM, TXT, TAG, DIM, PRE, CAL, REN, SUB) | [Build Greenwald research inputs](../examples/flows/sec_financial_statement_research_inputs.py) | [SEC EDGAR guide](sec_edgar.md) |
| SEC Greenwald research-input index | `quantmind.preprocess.index_sec_financial_statement_notes` | One or more `SecFinancialStatementNotesCollection` results | Source-faithful numeric and text records joined to filing, taxonomy, unit, period, dimensions and provenance, with broad search-topic hints | [Build Greenwald research inputs](../examples/flows/sec_financial_statement_research_inputs.py) | [Greenwald SEC research inputs](greenwald_research_inputs.md) |
| SEC beneficial-ownership search | `quantmind.flows.search_sec_beneficial_ownership` | Ticker or CIK; `SecBeneficialOwnershipSearchCfg` with query terms and bounded date/page limits | Cross-filer Schedule 13D/G candidate documents with filing URL, filer CIK, accession, query and search provenance | [Search beneficial ownership filings](../examples/flows/sec_beneficial_ownership_search.py) | [Greenwald ownership search](greenwald_ownership_search.md) |
| SEC filing narrative evidence | `quantmind.preprocess.index_sec_filing_narratives` | `SecFilingDocuments` or `SecFilingArchiveCollection` from existing SEC collectors | Source-linked sections from 10-K, 8-K, proxy and exhibit text, with heading paths, extracted-text line locators and discovery topics | [Build a narrative evidence index](../examples/flows/sec_filing_narrative_index.py) | [Greenwald narrative evidence](greenwald_narrative_evidence.md) |
| Unified Greenwald SEC dossier | `quantmind.preprocess.index_sec_greenwald_dossier` | Explicit `SecIssuer` plus any already-collected SEC evidence indexes | One searchable issuer dossier linking financial facts, narratives, tables, footnotes, risk leads, ownership and coverage; candidate relationships and source provenance remain explicit | [Build a Greenwald SEC dossier](../examples/flows/sec_greenwald_dossier.py) | [Greenwald SEC dossier](greenwald_sec_dossier.md) |
| Greenwald asset value and EPV | `quantmind.knowledge.AssetValuation`, `EarningsPowerValuation` | Explicit asset adjustments, normalized earnings adjustments, tax, maintenance capex, capitalization rate, net debt and diluted shares | Reproduction/liquidation net asset value and no-growth EPV, including per-share calculations | [Asset value and EPV](../examples/knowledge/greenwald_asset_epv.py) · [Evidence-linked EPV bridge](../examples/knowledge/greenwald_epv_bridge.py) | [Greenwald valuation guide](greenwald_valuation.md) |
| News collection | `quantmind.flows.collect_news` | `NewsWindow`, `NewsCollectionCfg` | `NewsBatch` from `quantmind.preprocess` | [Collect news](../examples/flows/collect_news.py) | [News collection design](../contexts/design/flow/news.md) |
| Bounded fan-out | `quantmind.flows.batch_run` | Operation inputs and shared config | `BatchResult` | [README usage](../README.md#-usage-examples) | API docstrings |
| Local semantic search | `quantmind.library.LocalKnowledgeLibrary` | `BaseKnowledge` or `PaperSemanticResult`, `SemanticQuery` | `list[SemanticHit]` | [Library example](../examples/library/README.md) | [Library guide](library.md) |
| Page-aware document RAG | `quantmind.rag.chunk_parsed_document`, `quantmind.rag.retrieve_parsed_document` | `ParsedDocument`, splitter config, and query | `tuple[ParsedDocumentHit, ...]` | [Paper RAG](../examples/rag/paper.py) | [Document RAG design](../contexts/design/rag/document.md) |

Import observable ETL authoring primitives from `quantmind.etl`, public inputs
and configs from `quantmind.configs`, flow operations and builders from
`quantmind.flows`, and cognitive services from `quantmind.mind`. Import result
contracts from the canonical layer shown in the catalog.

## Public-Network Sources

| Source | Source selection | Operation | Live-network component smoke test |
|---|---|---|---|
| SEC EDGAR and Greenwald research | Ticker or CIK via SEC submissions, Company Facts and bounded filing datasets | `collect_sec_financials`; `collect_sec_greenwald_research` | `python scripts/verify_sec_edgar_e2e.py` and `python scripts/verify_sec_greenwald_research_e2e.py` (set `SEC_USER_AGENT`) |
| PR Newswire | `NewsWindow(source="pr-newswire", ...)` | `collect_news` | `python scripts/verify_news_e2e.py` |
| arXiv Transformer PDF | `ArxivIdentifier(id="1706.03762v7")` | `PaperFlow(PaperSemanticCfg).build`, persistence, reopen, search, and resolution | `python scripts/verify_pdf_rag_e2e.py` |
| Golden paper PDF (structure) | `LocalFilePath(...golden/paper.pdf)` | `PaperFlow.build`, standalone `put`/`open_structure`, and `AgenticRetriever.retrieve` | `python scripts/verify_structure_e2e.py` |

The SEC smoke tests check a bounded AAPL filing/facts collection and the unified Greenwald SEC-to-case-report path against the public SEC APIs. The Greenwald run keeps SEC requests sequential, exports an ephemeral hash-verified case bundle, and exercises the report CLI without creating valuation inputs. Set `SEC_USER_AGENT` to an application name and monitored contact email; the script skips cleanly when it is absent.

The PR Newswire smoke test checks the public RSS feed, a complete preceding
24-hour listing window, and ticker-hint recall on a bounded sample of up to 25
article pages. The `news` job in `.github/workflows/e2e.yml` runs daily, on
manual dispatch, and only on pull requests that change its dependency paths.
It is not a required merge check, so external PR Newswire availability cannot
block unrelated changes.

The `paper-flow` job fetches exact arXiv revision `1706.03762v7`, preserves at
least 15 pages, runs bounded `gpt-5.6-luna` summarization, persists summary and
chunk projections with `text-embedding-3-small`, reopens the database, searches
both artifact kinds, and resolves every hit. It runs daily, manually, and on
pull requests that change its dependency paths, and it remains non-required
because arXiv and model providers are public-network dependencies.

The `structure` job builds a self-contained `PaperStructureTree` from the local
golden fixture PDF under the default model, dumps and reopens it through the
library unchanged, and runs a real `AgenticRetriever` traversal. It exercises the
one path offline tests mock away (a real structured-output draft call and a real
agentic loop). It runs daily, manually, and on pull requests that change its
dependency paths, and it remains non-required because model providers are a
public-network dependency.
When the repository `OPENAI_API_KEY` secret is unavailable, the job emits an
explicit skip notice instead of reporting an implementation failure; the
catalog command remains the direct way to run the same bounded slice locally.

## Verification

Run the deterministic required verification for every change:

```bash
bash scripts/verify.sh
```

It covers formatting, linting, typing, import boundaries, unit tests, and
coverage, and must remain network-free. The required `.github/workflows/ci.yml`
workflow runs this same harness after file-hygiene hooks. When a change affects
a public-network component, also run every applicable live-network smoke test
listed above; `.github/workflows/e2e.yml` owns those component jobs.

## Adding a Public Operation or Source

Use the `quantmind-dev` component workflow. A public operation is not complete
until its typed contract, package exports, offline tests, focused example,
design or guide, and catalog row agree. A public-network source additionally
needs mocked source tests plus a bounded live verifier and component job in
`.github/workflows/e2e.yml`.

Each live component owns one `scripts/verify_<component>_e2e.py` command and
one named job in the existing `e2e.yml`. Extend the workflow's precise PR path
filter for the component. When multiple live jobs exist, use GitHub-native
per-job change detection so only affected component jobs run. Add commands only
to the catalog above; root agent guidance stays component-neutral. Do not
create a workflow per component or a generic E2E runner, registry, or base
class.
