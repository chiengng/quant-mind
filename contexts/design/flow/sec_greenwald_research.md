# Collect SEC evidence for Greenwald research

## Status

Implemented as `quantmind.flows.collect_sec_greenwald_research`. The function
coordinates existing source-specific collectors and indexers; individual
source collections remain canonical and are returned intact.

## Responsibilities

The flow owns orchestration only. It does not duplicate SEC parsing, download
logic, evidence typing, or accounting rules already owned by source collectors
and preprocess indexers.

The collection sequence is deliberately serial to respect SEC request pacing:

1. Company submissions and Company Facts.
2. Financial Statement and Notes dataset archives.
3. Issuer filing accession archives and their artifacts.
4. Inline XBRL, native XBRL and taxonomy evidence.
5. Cross-filer Schedule 13D/G search candidates.
6. Issuer-CIK-filtered Forms 3/4/5 datasets.
7. Optional CUSIP-filtered Form 13F holdings datasets.
8. Source-specific indexes, coverage report and final dossier.

The returned `SecGreenwaldResearchBundle` retains every raw collection and
derived index. `source_scopes` records forms and date bounds independently for
each source family; the bundle must not imply that every SEC collection used
one identical scope.

## Association rules

- Issuer filing and XBRL observations remain linked to the issuer's filings.
- Schedule 13D/G search hits remain cross-filer candidates until the original
  filing is reviewed.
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

## Verification

Offline flow tests mock each source collector and indexer to prove that all
required source families are called, raw collections are returned, scopes
remain distinct, and Form 13F cannot be enabled without CUSIPs. Live SEC calls
remain a separate bounded smoke-test concern.
