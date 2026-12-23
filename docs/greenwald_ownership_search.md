# Cross-filer SEC beneficial-ownership discovery

Schedule 13D and 13G filings are submitted by beneficial owners and reporting
persons. The filer is therefore often not the issuer whose securities are the
subject of the filing. Searching only the issuer's submissions history cannot
provide complete beneficial-ownership coverage.

QuantMind's `search_sec_beneficial_ownership` flow uses EDGAR Full-Text Search
to discover candidate Schedule 13D/G documents across reporting filers. The
search terms include the resolved issuer name and caller-supplied identifiers
such as ticker, CIK, security name or CUSIP. The flow deliberately does not set
the EFTS `ciks` filter: that filter scopes the filer, which would exclude the
third-party reporting persons this search is intended to find.

## Example

```python
import asyncio
from datetime import date

from quantmind.configs import SecBeneficialOwnershipSearchCfg
from quantmind.flows import search_sec_beneficial_ownership

async def main():
    cfg = SecBeneficialOwnershipSearchCfg(
        user_agent="QuantMind research contact@example.org",
        query_terms=("AAPL", "0000320193"),
        start_date=date(2020, 1, 1),
        end_date=date(2026, 12, 20),
        max_pages_per_query=10,
        max_hits=1_000,
    )
    result = await search_sec_beneficial_ownership("AAPL", cfg=cfg)
    for hit in result.hits:
        print(
            hit.form,
            hit.filing_date,
            hit.filer_cik,
            hit.accession_number,
            hit.document_url,
            hit.query,
        )
    for warning in result.warnings:
        print("WARNING:", warning)

asyncio.run(main())
```

## Acquiring primary documents and exhibits

The cross-filer collector resolves each hit's accession against the reporting
filer's SEC submissions history, including applicable historical shards, before
assigning a primary-document role. It downloads the accession manifest and
bounded folder artifacts. The true filing primary is returned as
`primary_document`; the exact EFTS-matched file is returned separately as
`matched_document` when its source differs. This matters because EFTS searches
individual documents and can match an exhibit rather than the Schedule 13D/G
cover document.

If the primary filename cannot be resolved from submissions metadata, the
collector does not promote the search-hit filename to primary. It retains the
matched document as a candidate, preserves available submission/manifest
provenance, and emits a warning. Each downloaded body has its own SEC Archives
URL and SHA-256; those hashes are separate from the hash of the EFTS response.
Other accession-folder exhibits remain separate artifact candidates, with
extraction failures and byte/entry-limit skips represented in warnings and
coverage metrics.

## Interpretation and limitations

This flow returns **candidate documents**, not confirmed issuer-ownership
relationships. A company name, ticker or CIK can appear incidentally in an
exhibit or unrelated disclosure. Each candidate must be checked against the
Schedule 13D/G cover page and Item 2 to verify the issuer, class of securities,
CUSIP, reporting persons, beneficial ownership, voting/dispositive power and
purpose. The returned document URL points to the exact SEC Archives file.

The SEC describes Full-Text Search as covering electronic EDGAR filings since
2001, including attachments. It is not a complete record of paper submissions.
The JSON endpoint used by this flow is the search UI's backend and is not a
formally documented SEC developer API. Its response schema or behavior may
change. The adapter is isolated, bounded, and preserves each query, page,
response URL, SHA-256 and retrieval timestamp. It warns when the search result
window or configured limits can truncate discovery.

Search hits represent documents, not unique accessions. Exhibits from one
filing can produce multiple hits. The collection deduplicates the same
accession/filename pair across search terms, but retains distinct documents
within an accession and the query that found each retained document.

This flow does not infer beneficial ownership from Form 13F or insider
transactions, does not automatically calculate ownership percentages, and
does not silently consolidate amendments. It is a discovery layer; source
filings and amendments remain authoritative.
