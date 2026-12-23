# SEC evidence coverage and refresh diagnostics

## Quick Summary

- **Purpose**: Describe observed SEC filing/fact coverage, collection scope, amendment representation, archive extraction completeness and source provenance; compare snapshots to support controlled refresh.
- **Read when**: Performing historical backfills, incremental refreshes, QA of collection bounds or reviewing missing filing/artifact coverage.
- **Load next**: Read the [coverage diagnostics guide](../../../docs/greenwald_sec_evidence_coverage.md) and implementation in `quantmind/preprocess/sec_evidence_coverage.py`.
- **Status**: Implemented as a pure report/diff over already-collected source results; persistence and scheduling remain caller responsibilities.

## Contents

- [Scope and observed coverage](#scope-and-observed-coverage)
- [Archive completeness](#archive-completeness)
- [Historical refresh comparison](#historical-refresh-comparison)
- [Boundaries](#boundaries)

## Scope and observed coverage

Caller-supplied forms and filing-date bounds are retained in the report because collection result types do not uniformly preserve their input configuration. Per-source reports retain observed forms, accessions, amendment counts, filing-date/report-period ranges, warnings, source-artifact counts and missing provenance.

## Archive completeness

For each archive filing, compare manifest-listed entries with artifact records, count failed extractions and missing source/text, and flag missing primary artifacts. The manifest count and selected artifact count remain separate.

## Historical refresh comparison

The snapshot contains sorted accessions, source-artifact URL/hash identities and source coverage counts. Comparing prior and current snapshots highlights newly observed accessions, newly observed artifacts, changed source hashes and records no longer present in the refreshed query result.

## Boundaries

The report cannot guarantee complete EDGAR coverage. No-longer-observed is not a deletion; it may reflect changed filters, limits, source availability or extraction outcomes. No requests, storage, scheduled backfill, filing reconciliation or financial calculations occur in the indexer.
