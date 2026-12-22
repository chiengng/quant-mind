# Collect SEC evidence for Greenwald research

## Quick Summary

- Use `quantmind.flows.collect_sec_greenwald_research` for one bounded SEC collection.
- The bundle preserves original collections, derived indexes, source scopes, hashes and warnings.
- DERA periods are discovered from official SEC index pages when ZIP URLs are not supplied.
- Schedule 13D/G search hits and downloaded documents/exhibits remain cross-filer candidates until their subject issuer and security are verified.
- Form 13F requires a verified caller-supplied CUSIP crosswalk; it is not proof of beneficial ownership.

## Contents

- [Status](#status)
- [Responsibilities](#responsibilities)
- [Association rules](#association-rules)
- [Scope and limits](#scope-and-limits)
- [Verification](#verification)

## Status

Implemented as `quantmind.flows.collect_sec_greenwald_research`. The function
coordinates existing source-specific collectors and indexers; individual
source collections remain canonical and are returned intact.

## Responsibilities

The flow owns orchestration only. It does not duplicate SEC parsing, download
logic, evidence typing, or accounting rules already owned by source collectors
and preprocess indexers.

The collection sequence is deliberately serial to respect SEC request pacing:

1. Company submissions and Company Facts, including historical submission shards.
2. Financial Statement and Notes dataset archives discovered for the date window.
3. Issuer filing accession archives and their artifacts.
4. Inline XBRL, native XBRL and taxonomy evidence.
5. Cross-filer Schedule 13D/G search candidates, filer submissions metadata,
   actual primary documents and exact EFTS-matched files (which may be exhibits).
6. Bounded supporting exhibits and files in each candidate accession folder.
7. Issuer-CIK-filtered Forms 3/4/5 datasets.
8. Optional CUSIP-filtered Form 13F holdings datasets.
9. Source-specific indexes, coverage report and final dossier.

The returned `SecGreenwaldResearchBundle` retains every raw collection and
derived index. `source_scopes` records forms, date bounds, source URLs, record
limits and collected counts independently for each source family; the bundle
must not imply that every SEC collection used one identical scope.

## Association rules

- Issuer filing and XBRL observations remain linked to the issuer's filings.
- Schedule 13D/G search hits, resolved primary filings, matched files and
  supporting exhibits remain cross-filer candidates until the filing's subject
  issuer, security class, CUSIP and reporting-person disclosures are reviewed.
  A matched EFTS exhibit is never promoted to primary merely because it matched.
- Insider transactions remain tied to the issuer-CIK-filtered dataset.
- Form 13F requires a caller-supplied CUSIP crosswalk and remains a
  CUSIP-filtered candidate; it is not proof of beneficial ownership.

The orchestrator never infers CUSIPs from ticker symbols, never treats an
unavailable archive as a zero count, never collapses amendments, never selects
conflicting values and never calculates value.

## Scope and limits

The function is bounded by the forms, date windows, URLs, SEC result ceilings
and artifact/row/byte caps in each config. These independent scopes are exposed
in the result. An empty search result, bounded result or unavailable dataset is
a collection gap, not proof that no SEC disclosure exists. Public SEC datasets
are convenience extracts and remain secondary to original filing artifacts.

Schedule 13D/G search uses SEC EDGAR Full-Text Search, whose electronic index
does not represent paper filings and can return incidental name/security
matches. Original filing folder downloads are limited by per-hit count,
manifest-entry, artifact-count and byte caps. An omitted or unextractable
attachment remains visible through the manifest, warning and source status.

## Verification

Offline flow tests mock each source collector and indexer to prove that all
required source families are called, raw collections are returned, scopes
remain distinct, and Form 13F cannot be enabled without CUSIPs. Live SEC smoke
tests verify public index-page retrieval, source fingerprints, bounded period
selection and issuer filing artifact extraction. Search candidate downloads
remain a separately bounded live test.
