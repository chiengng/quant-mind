# Greenwald research-case bundle: design audit

**Status:** design proposal; no product code changed by this task  
**Audit baseline:** master 6b357da9864051ba324c1cb208057c0278ed72db  
**Task:** G-AUTO-02

This note specifies the design audit for a reusable, reproducible Greenwald research-case manifest. It is not approval to create or select issuer inputs. The case assembler should package explicitly reviewed evidence, assumptions and existing calculation artifacts; it must not make accounting judgments.

## 1. Findings from the current code

### Existing SEC research bundle

`SecGreenwaldResearchBundle` in `quantmind/flows/sec_greenwald_research.py` is a frozen dataclass that joins:

- Issuer identity and SEC collections (Company Facts/submissions, Financial Statement and Notes, filing archive, Inline/native XBRL, taxonomy, ownership search/documents and insider transactions).
- Derived research indexes (unified financial evidence, evidence review, filing narratives/tables, capital-structure risk, fact-version history, capex/reinvestment and unusual-item reviews).
- Per-family source scopes, coverage report, dossier, readiness report, review bundle and warnings.

This is a collection/orchestration result, not a complete valuation case. It does not itself contain a reviewed input ledger, all valuation artifacts or an immutable case serialization contract.

### Existing cross-artifact validator

`build_greenwald_validation_report` in `quantmind/knowledge/greenwald_validation.py` already validates supplied artifacts against readiness and checks company identity, information cutoff, reporting period, monetary unit, diluted-share count/share scale and other claim/currency consistency where applicable.

Its output is a `GreenwaldValidationReport` containing criterion entries with evidence IDs, assumption names, unresolved comparison IDs, quantitative-artifact names, external-research requirements and limitations. The report's top-level identity is currently company plus criteria; it is not a full case manifest.

**Do not rebuild this validator.** The case assembler should call it and retain its exact result.

### Existing issuer-specific example

`quantmind/knowledge/ko_greenwald_case.py` demonstrates how the existing normalization, EPV and asset bridge contracts can be assembled with source references and explicit assumptions. It is deliberately KO-specific and contains hard-coded filing references and illustrative analyst inputs.

It is not a reusable case abstraction. Do not copy its issuer facts, dates, source IDs, numerical inputs or assumptions into a generic model or test fixture.

### Existing persistence

`LocalKnowledgeLibrary` in `quantmind/library/local.py` persists canonical `BaseKnowledge` and paper-structure artifacts. Its SQLite store is not currently a persistence contract for the complete SEC Greenwald bundle or the Greenwald valuation dataclasses.

Do not force the full research case into the semantic knowledge library merely because it uses SQLite. A case bundle is an auditable structured artifact, not a semantic search document.

## 2. Proposed responsibility boundary

The case assembler should be a deterministic packaging and validation boundary:

1. Accept an explicitly approved issuer identity, valuation information cutoff and reporting-period/basis declaration.
2. Accept an immutable SEC research snapshot reference and its source manifest/hash.
3. Accept human-selected evidence references and explicit analyst assumptions.
4. Accept already-built normalization, asset-value, EPV, franchise, scenario and margin-of-safety artifacts where supplied.
5. Call the existing cross-artifact validator.
6. Assemble a versioned case manifest with warnings and unresolved states.
7. Serialize and hash the case deterministically for replay.

It must not:

- Choose an authoritative filing or fact when multiple candidates exist.
- Infer missing issuer inputs or assumptions.
- Convert unknown/unavailable/uncollected/conflicted values to zero.
- Decide whether an adjustment is non-recurring or whether capex is maintenance versus growth.
- Infer replacement cost, asset condition, moat, sustainable earnings or investment attractiveness.
- Merge parent, subsidiary, filer or reporting-person evidence without an explicit relationship.

## 3. Proposed manifest sections

These are conceptual sections, not a final class/API signature. Reuse existing domain models where their contracts fit; do not duplicate them.

| Section | Required content |
|---|---|
| Schema and identity | Schema version, case ID, issuer CIK and display/legal name, creation timestamp |
| Information boundary | Valuation information cutoff, valuation date, selected reporting period and period type |
| Comparability basis | Reporting currency, monetary unit/scale, diluted-share unit/scale and any explicitly stated conversion basis |
| SEC snapshot reference | Immutable snapshot ID/hash, source-manifest hash, collection timestamp and per-source-family scope/status |
| Evidence selections | Stable evidence IDs, source locator/accession/form/filed date, concept/dimension, period, unit, selected value and explicit selection rationale |
| Assumptions | Existing typed analyst assumptions with name, value, unit, rationale, as-of timestamp and source/reference |
| Calculation artifacts | References or typed payloads for normalization, NAV/asset bridge, EPV, franchise, scenarios and margin of safety |
| Validation | Exact existing GreenwaldValidationReport result, not a parallel reimplementation |
| Unresolved items | Unknown, unavailable, uncollected, not applicable, conflicted, not comparable and human-review-required states |
| Market observations | Market-price value, source and observation timestamp kept separate from the valuation information cutoff |

Optional valuation artifacts must remain absent when not supplied. Absence is not a zero-valued artifact and must not be silently represented as one.

## 4. Invariants and serialization rules

- Issuer CIK is the stable primary scope key. Display-name equality alone is insufficient.
- Every selected evidence reference must resolve to the pinned source snapshot or an explicit external-source record.
- Retain source URL/locator, retrieval time, source hash, accession, form, filing date, source concept and dimension where available.
- Keep as-filed, amended, derived and analyst-adjusted values distinguishable.
- Period type and end date must be explicit; LTM, fiscal year, calendar year and interim periods are not interchangeable.
- Currency, monetary scale, share unit and diluted-share scale must be explicit. Do not compare unlike units.
- Market-price observation time is not the same as the valuation information cutoff.
- Decimal values must round-trip without binary-float conversion; canonical serialization should encode exact decimal strings.
- Dates and timestamps use unambiguous ISO-8601 forms with timezone where time-of-day matters.
- Canonical serialization must have stable field ordering and stable ordering for set-like collections; source order must be retained where it carries meaning.
- Hash the canonical serialized manifest and retain the schema version used to produce it.
- Unknown, unavailable, uncollected, not applicable, conflicted and not comparable are distinct states. Unknown is never zero.
- Preserve warnings and limitations verbatim; classification may add structured categories but must not suppress original messages.

## 5. Recommended implementation sequence

1. Finalize the manifest contract and identify the existing models that can be referenced or embedded without conversion loss.
2. Implement a pure typed manifest and deterministic JSON serialization/hash function.
3. Implement an assembler that packages only supplied/reviewed artifacts and invokes the existing validator.
4. Add round-trip, stable-hash, schema-version and mismatch-rejection tests.
5. Add an export/import replay path using an immutable source snapshot reference.
6. Only then decide whether a dedicated SQLite repository adapter is needed. The current LocalKnowledgeLibrary is not the default persistence target.

Start with a portable versioned JSON case artifact. Keep raw SEC files in their existing immutable source archive and reference them by source-manifest/hash rather than copying large binary filings into the case manifest. If durable indexed storage is later required, introduce a dedicated case repository interface rather than widening semantic-library types.

## 6. Acceptance tests for the eventual implementation

- Identical reviewed inputs produce identical canonical bytes and content hash.
- Changing any selected evidence, assumption, period, unit or source snapshot changes the hash.
- Exact Decimal values survive serialize/deserialize without precision loss.
- Dates, timestamps and market-price observation time round-trip distinctly.
- CIK mismatch is rejected even when company display names happen to match.
- Cutoff, reporting period, currency, monetary unit, share unit and share scale mismatches are rejected or explicitly marked not comparable according to the existing validator contract.
- A missing optional artifact remains absent; no default zero is inserted.
- Unknown, unavailable, uncollected and conflicted inputs survive round-trip as distinct states.
- Every selected evidence ID resolves to a source locator in the pinned snapshot manifest.
- The existing validator's evidence IDs, assumption names, unresolved comparison IDs and limitations are retained exactly.
- Schema-version mismatch is explicit; no silent best-effort migration changes values or provenance.

## 7. Open decisions before product implementation

1. Whether case ID is caller-supplied or generated. Recommendation: caller-supplied stable business identifier plus a separate deterministic content hash.
2. Whether calculation artifacts are embedded or referenced. Recommendation: embed small typed calculation outputs; reference the raw SEC snapshot and large source artifacts by immutable hash.
3. Whether a file export is sufficient for the first iteration. Recommendation: yes; defer SQLite case storage until an actual retrieval/query requirement is established.
4. Which exact existing evidence-selection type is canonical for the case. Audit and reuse `GreenwaldEvidenceReference` / selection contracts rather than inventing a second evidence vocabulary.
5. Which external market/industry provider is approved. This remains a separate blocked task (G-AUTO-04); no provider or data is assumed here.

## 8. Human-controlled inputs remain outside automation

Issuer approval, cutoff approval, authoritative filing/fact selection, accounting normalization, asset-condition/replacement values, maintenance-versus-growth capex classification, sustainable earnings, capitalization assumptions and franchise judgments remain human-controlled. The assembler validates and records these inputs; it does not decide them.
