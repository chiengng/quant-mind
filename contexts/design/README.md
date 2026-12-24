# QuantMind Design

## Quick Summary

- **Purpose**: Find accepted designs for QuantMind packages and public operations.
- **Read when**: A task changes architecture, package responsibilities, public behavior, or a required validation rule.
- **Load next**: Open only the domain design that matches the task, then read that page in full before implementation.
- **Authority**: These pages explain agreed behavior. Each page lists any part that is not implemented yet.

## Contents

- [Design Index](#design-index)
- [Organization Rules](#organization-rules)

This directory records QuantMind engineering decisions. Use it to understand which package owns each step, how packages work together, and what behavior an implementation must preserve.

## Design Index

| Domain | Design |
|---|---|
| Positioning | [What QuantMind is: workbench, V1/V2 bets, evaluation, production](positioning.md) |
| Flow | [Source-first paper flow](flow/paper.md) |
| Flow | [Collect SEC evidence for Greenwald research](flow/sec_greenwald_research.md) |
| Knowledge | [Paper sources, artifacts, citations, and locators](knowledge/paper.md) |
| Knowledge | [Greenwald asset value and earnings power](knowledge/greenwald.md) |
| Knowledge | [Greenwald evidence-to-validation architecture](knowledge/greenwald_validation.md) |
| Knowledge | [Normalize Greenwald accounting inputs with provenance](knowledge/greenwald_accounting.md) |
| Preprocess | [Join SEC filing facts and notes for Greenwald research](preprocess/sec_research_inputs.md) |
| Preprocess | [Index SEC filing narratives for Greenwald research](preprocess/sec_filing_narratives.md) |
| Preprocess | [Discover SEC beneficial-ownership filings across filers](preprocess/sec_ownership_search.md) |
| Preprocess | [Expand SEC filing coverage for Greenwald research](preprocess/sec_filing_coverage.md) |
| Preprocess | [Unify SEC financial evidence](preprocess/sec_unified_financial_evidence.md) |
| Preprocess | [Index SEC capital-structure and risk evidence](preprocess/sec_capital_structure_risk.md) |
| Preprocess | [Index SEC filing tables and footnotes](preprocess/sec_filing_tables.md) |
| Preprocess | [Review SEC evidence coverage and refresh snapshots](preprocess/sec_evidence_coverage.md) |
| Preprocess | [Assemble a unified Greenwald SEC research dossier](preprocess/sec_greenwald_dossier.md) |
| Preprocess | [Assess SEC evidence readiness for Greenwald research](preprocess/sec_greenwald_readiness.md) |
| Flow | [News collection](flow/news.md) |
| Preprocess | [Page-aware multimodal PDF parsing](preprocess/pdf.md) |
| RAG | [Page-aware document chunking and retrieval](rag/document.md) |
| Library | [Local knowledge storage and meaning-based search](library/local.md) |
| Mind | [Build and retrieve from a page-preserving structure tree](mind/retrieval.md) |
| Operations | [Public operation naming](operations/naming.md) |
| Operations | [Orchestration and construction altitude](operations/orchestration.md) |
| Operations | [Observable whole-run and micro-batch ETL](operations/etl.md) |
| Utils | [Cross-provider structured output](utils/structured_output.md) |
| Utils | [Collect per-run token and timing usage from SDK traces](utils/usage.md) |

## Organization Rules

- Organize designs directly by package or feature, such as `flow/`, `knowledge/`, `library/`, `operations/`, or `preprocess/`. Do not add an intermediate `components/` directory.
- Keep this page as the single global design index. Domain directories do not need their own index.
- Add a design page only for real design content. Do not create empty directories, placeholders, or speculative component pages.
- State whether a document describes current behavior, planned behavior, or both. List current gaps so readers can distinguish a plan from working code.
- Write headings and summaries as an action plus a concrete object. Avoid unexplained project shorthand and define any necessary domain term when it first appears.
- Use code and tests to check current behavior. Keep `docs/` focused on user-facing guides, examples, and catalogs; those pages may link here but must not maintain a second copy of a design.
- Follow the [contexts authoring standard](../../.agents/skills/quantmind-dev/references/write-contexts.md) when adding or editing a page — required page structure, index registration, and Mermaid diagram guidance live there.
