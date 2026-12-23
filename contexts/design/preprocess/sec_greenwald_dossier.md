# Assemble a unified Greenwald SEC evidence dossier

## Quick Summary

- **Purpose**: Provide one issuer-scoped index over existing SEC financial, narrative, table, risk, ownership and coverage results.
- **Status**: Implemented in Phase 25 as a pure integration layer; no network ingestion is performed here.
- **Load next**: Read the public dossier guide and source-specific designs for the collections being combined.

## Contents

- [Inputs and identity](#inputs-and-identity)
- [Evidence contract](#evidence-contract)
- [Navigation, coverage and comparisons](#navigation-coverage-and-comparisons)
- [Greenwald boundary](#greenwald-boundary)
- [Validation](#validation)

## Inputs and identity

The caller supplies an explicit SecIssuer. Financial evidence, filing narratives,
filing tables, capital-structure risk leads, the SEC coverage report and Form
3/4/5 insider dataset collections must agree with that issuer CIK. A mismatched
input is rejected instead of merged.

The cross-filer Schedule 13D/G search collection and Form 13F collection do not
carry a verified subject-issuer CIK. They are attached only within the caller's
explicit dossier scope and remain marked as candidates:

- Full-text 13D/G search results are cross_filer_search_candidate.
- 13F rows are cusip_filtered_candidate.
- Form 3/4/5 rows are issuer_cik_filtered_dataset.

The index does not claim that a search match proves the issuer is the subject
company, that a CUSIP belongs to the issuer, or that a 13F position is
beneficial ownership.

## Evidence contract

Each record retains:

- Dossier issuer CIK/name and the source-specific association status.
- Evidence family, source family, accession, form, filing/report dates and
  reporting filer CIK where the source exposes it.
- Original filename and narrative section, table, footnote or line locators.
- Raw values, units, text, dimensions, matched terms and discovery query where
  available.
- Source URL, original response/artifact SHA-256 and retrieval timestamp.
- The original typed source record, including its underlying source record.

For third-party ownership search hits, the EFTS response hash is kept separate
from every downloaded SEC Archives artifact. The acquisition flow resolves the
filer's accession through submissions metadata, returns the actual primary
filing document separately from the exact matched file (which may be an
exhibit), and retains the accession manifest and bounded attachments. If the
primary cannot be resolved, no search-hit filename is assumed to be primary.
Each downloaded body retains its own URL and SHA-256.

## Navigation, coverage and comparisons

The dossier supports lookup by Greenwald topic, evidence type and accession,
plus a text search over source text and labels. Filing-history entries remain
separate by accession, form and filer; amendments are not collapsed.

Financial comparison candidates are grouped only for an exact match on
concept, period, unit and dimension context across multiple source families.
They are offered for manual inspection. The index never decides which
observation is authoritative or labels differences as errors.

Topic coverage uses these states:

- evidence_available: at least one issuer-linked or issuer-CIK-filtered record.
- candidate_only: only cross-filer search or CUSIP-filtered candidates exist.
- no_indexed_evidence: the supplied collections contain no record for the
  topic; this is not proof that no SEC disclosure exists.

Phase 24 coverage diagnostics are attached without replacing their source
inventories, warnings, hashes or refresh snapshot.

## Greenwald boundary

This module organizes reported SEC evidence. It does not estimate replacement
or liquidation value, identify maintenance capex from reported capex, normalize
earnings, assess management quality, prove competitive advantage, resolve
ownership, or calculate any valuation output. External research and analyst
judgment remain separately sourced.

## Validation

Tests cover source locators, cross-filer candidate status, primary-document
resolution, an exhibit hit kept separate from the primary, unresolved-primary
fallback behavior, accession-folder artifact indexing, issuer-CIK validation,
zero-result interpretation, source-family comparisons and the distinct
association limits of insider and 13F dataset rows.
