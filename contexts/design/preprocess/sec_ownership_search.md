# Discover SEC beneficial-ownership filings across filers

## Quick Summary

- **Purpose**: Find candidate Schedule 13D/G filings submitted by reporting persons other than the issuer being researched.
- **Read when**: Building an ownership and control history for an issuer, including activist, institutional or other beneficial-owner disclosures.
- **Load next**: Read the [ownership search guide](../../../docs/greenwald_ownership_search.md) and implementation in `quantmind/flows/sec_ownership_search.py`.
- **Status**: Implemented as a bounded adapter over the SEC EDGAR Full-Text Search JSON endpoint; issuer association still requires review of the filing itself.

## Contents

- [Why issuer submissions are insufficient](#why-issuer-submissions-are-insufficient)
- [Search contract](#search-contract)
- [Candidate document identity](#candidate-document-identity)
- [Coverage and limitations](#coverage-and-limitations)

## Why issuer submissions are insufficient

Schedule 13D and 13G filings are submitted by beneficial owners and reporting persons. Their filer CIK is therefore commonly different from the issuer CIK. Querying only the issuer's submissions history cannot discover the complete set of third-party filings.

The flow searches the issuer's resolved name and caller-supplied query terms across all filers. It intentionally does not set EFTS's `ciks` filter because that filter scopes the filer rather than the issuer named in the document.

## Search contract

`SecBeneficialOwnershipSearchCfg` requires one or more distinct non-empty query terms, allows a filing-date range, and bounds pages per term and total unique documents. Forms are restricted to SC 13D, SC 13D/A, SC 13G and SC 13G/A.

The issuer name is always searched in addition to the configured terms. Supply a ticker, CIK, security name or CUSIP where it is likely to improve recall. Search syntax is EDGAR keyword/phrase syntax, not natural-language search.

The adapter uses the SEC search UI's JSON endpoint. The SEC documents the Full-Text Search product, but does not publish a stable developer contract for this JSON endpoint. Keep this transport isolated, send the same contact-bearing User-Agent as other SEC requests, and preserve the request URL and downloaded response hash.

## Candidate document identity

Each hit represents a document, not a unique filing. The accession, filename, filer CIKs, form, filing date, report date, document type, display names, exact SEC Archives URL, query that found it, and search-response provenance are retained.

The parser keeps multiple documents in one accession and deduplicates only the same accession/filename pair across repeated query terms. Amendments remain separate documents and filings.

The acquisition flow resolves the accession against that reporting filer's SEC
submissions JSON and any overlapping historical shards. It retains the true
primary filing document separately from the exact EFTS-matched document; an
EFTS hit may be an exhibit. If submissions metadata cannot resolve the primary
filename, the matched file is not relabelled as primary. The accession manifest
and bounded supporting artifacts are retained with their own SEC Archives
URLs and SHA-256 hashes. The dossier receives separate candidate records for
the primary document, matched file and additional attachments.

A match is a candidate only. Verify the issuer name, class of securities,
CUSIP, reporting persons, beneficial ownership, voting/dispositive power and
stated purpose from the original cover page and Item 2. A company name or ticker can appear incidentally in an exhibit.

## Coverage and limitations

EDGAR Full-Text Search covers electronic filings and attachments indexed since 2001. It does not cover paper submissions. Search results are capped at 10,000 documents per query; split broad searches into date windows or narrower terms when the cap is reached. The configured page and hit limits can also truncate results and are surfaced as warnings.

The flow does not infer beneficial ownership from Form 13F or Forms 3/4/5, resolve CUSIP-to-issuer relationships, calculate ownership percentages, consolidate amendments, or determine whether a reporting person still owns the securities. These are separate evidence and research tasks.
