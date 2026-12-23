# SEC evidence coverage and refresh diagnostics

This guide describes a pure diagnostic layer over existing SEC collection
results. It does not retrieve filings, backfill datasets, persist state, or
make conclusions about the absence of an SEC filing or disclosure.

## Build a coverage report

`index_sec_evidence_coverage` accepts one or more already-collected sources:
SEC submissions/Company Facts, Financial Statement and Notes archives or
their indexed research records, the Phase 21 unified financial evidence index,
filing archives, narrative sections, addressable tables/footnotes, and Phase 22
capital-structure/risk leads. All supplied results must refer to the same
issuer CIK.

Supply the requested form list and filing-date range explicitly. Existing
collection result records do not all retain the originating caller's
configuration, so the report must not guess it. The report lists observed
forms, filing accessions, amendment accessions, filing-date and report-period
ranges per source, source hashes and retrieval timestamps, parser warnings,
and known missing provenance.

Requested forms not observed and returned filings outside the requested date
window are surfaced as scope findings. These findings describe this selected
collection only. They are not claims about all EDGAR filings or the absence
of a disclosure.

## Archive completeness diagnostics

For each supplied filing archive, the report compares the number of entries
listed by the accession manifest with artifact records returned by the
collector. It counts artifact errors, missing artifact source provenance,
missing text/raw content and missing primary artifacts. It also exposes
manifest counts, selected artifact counts and truncation warnings.

A selected artifact can be present as a typed record but skipped due to
per-file, aggregate-byte, nested-archive or other configured limits. That is
why archive manifest count, artifact record count and successfully extracted
content count are distinct.

## Historical and amendment coverage

Filing and report-period ranges are summarized independently for each source.
Forms ending in `/A` are counted as amendment accessions. The report does not
assume that an amendment replaces the original filing, nor that all
amendments were selected by the caller's form/date/max-document limits.
SEC dataset archives are reported individually, including their accession
counts and row/table truncation flags.

The scope audit is especially useful for historical backfills: record the
requested date range and forms with each snapshot; compare source accessions
and hashes after a subsequent collection; inspect changes and warnings before
assuming two result sets are equivalent.

## Compare snapshots for incremental refresh

Persist a `SecEvidenceCoverageReport` using the caller's chosen durable store,
then compare it with a later report:

```python
previous = index_sec_evidence_coverage(
    financials=prior_financials,
    filing_archive=prior_archive,
    requested_forms=("10-K", "10-K/A", "10-Q", "10-Q/A"),
    start_date=date(2015, 1, 1),
)
current = index_sec_evidence_coverage(
    financials=refreshed_financials,
    filing_archive=refreshed_archive,
    requested_forms=("10-K", "10-K/A", "10-Q", "10-Q/A"),
    start_date=date(2015, 1, 1),
)
diff = compare_sec_evidence_coverage(previous, current)
print(diff.newly_observed_accessions)
print(diff.changed_artifacts)
print(diff.no_longer_observed_accessions)
```

The comparison identifies newly observed accessions, artifacts, and source
hash changes. Items present in the previous snapshot but not in the new
snapshot are called `no_longer_observed`, not deleted: a different query
scope, smaller max-document limit, SEC source availability or extraction
failure can cause an item to disappear from a selected result.

The snapshot hash is deterministic for the normalized report content and
artifact fingerprints. It is not a cryptographic signature of an SEC filing
or proof of complete coverage. Callers remain responsible for durable
snapshot storage, scheduling/backfill policy, and checking SEC submissions
history for missing historical shards.

## Known SEC and collection limits

- Company Facts omits custom-taxonomy facts and dimensional disclosures;
  inspect filing XBRL and Financial Statement and Notes records for those.
- Financial Statement and Notes dataset archives are period-based; the
  configured URLs determine which periods can be observed.
- SEC archive collection is bounded by forms, dates, max documents, manifest
  entries, artifact counts and byte limits.
- Narrative/table coverage depends on selected filings and successful text
  extraction. PDF OCR is not performed.
- Cross-filer disclosures such as beneficial ownership, insider transactions
  and institutional holdings require the dedicated searches/datasets, not
  only the issuer's submissions history.
- A zero count, missing form, absent artifact, or missing fact is not evidence
  that an issuer has no relevant filing, fact, obligation or disclosure.

This is completeness diagnostics and refresh comparison, not a financial
calculation or investment conclusion.
