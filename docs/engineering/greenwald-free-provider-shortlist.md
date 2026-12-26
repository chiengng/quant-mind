# Greenwald external provider shortlist (free tiers)

Status: research only; no provider approved for implementation.

Reviewed: 2026-12-26. Re-check provider pricing, quotas and licence terms immediately before integration. "Free API access" is not equivalent to unrestricted use, redistribution, archival storage or commercial use.

## Existing primary source

### SEC EDGAR — keep as the canonical source

- Cost: free public submissions, XBRL/company-facts data and filing archives.
- Coverage: SEC registrants; not a general source of market prices, consensus estimates or all non-US issuers.
- Operational requirements: identify the client with a meaningful User-Agent, use efficient requests, and stay within the SEC's current fair-access rate (10 requests/second). The existing Greenwald collector intentionally paces SEC calls sequentially.
- Role: canonical filing facts and documents, with original accession, filing, URL, retrieval time and content hash preserved.
- Official references: https://www.sec.gov/search-filings/edgar-search-assistance/accessing-edgar-data and https://www.sec.gov/about/developer-resources.

## Candidate supplementary providers

| Provider | Advertised free access (checked 2026-12-26) | Potential Greenwald role | Material constraints |
|---|---|---|---|
| OpenFIGI | Public API; unauthenticated mapping 25 requests/minute, free API key increases mapping limit to 250/minute | Resolve ticker/exchange/security identifiers; detect ambiguous instruments | Identifier mapping only, not prices or fundamentals. Listed equities are default; delisted/unlisted lookup must be requested explicitly. https://www.openfigi.com/api/documentation |
| FRED | Free API key after account registration | Macro series: rates, inflation, yields and economic context | Series can be third-party-owned and carry additional copyright/use limits. Include the required FRED attribution notice and link to API terms. https://fred.stlouisfed.org/docs/api/terms_of_use.html |
| Distill Markets | Free plan advertises 150 requests/day, no card; SEC-verified fundamentals, Form 4, top 5 13F holders, blockholders and macro indicators | Optional consolidated access to fundamentals, insider and institutional ownership | Free grant is personal-use only. It does not grant commercial use, redistribution, republication or sublicensing. The service can change or withdraw features. Terms distinguish personal and commercial grants. https://www.distillmarkets.com/pricing and https://www.distillmarkets.com/legal/terms |
| Alpha Vantage | Free API key; ordinarily 25 requests/day; provider says verified open-source/educational projects may qualify for unlimited requests | Supplementary daily prices and selected fundamentals/market datasets | Must obtain confirmation that this public project/use qualifies for the unlimited quota. Free agreement excludes corporate/commercial use; real-time and 15-minute delayed US market data are premium-only. Full historical/adjusted coverage is restricted on some endpoints. https://www.alphavantage.co/support/ and https://www.alphavantage.co/terms_of_service/ |
| Financial Modeling Prep (FMP) | Basic plan advertises $0/month and 250 calls/day; EOD historical data and profile/reference data | Possible alternative for end-of-day prices and reference data | Current individual terms are personal, non-business and non-commercial only; prohibit redistribution/display and restrict systematic accumulation. Free plan may change. Not suitable as a shared data backend without a separate commercial licence. https://site.financialmodelingprep.com/pricing-plans and https://site.financialmodelingprep.com/terms-of-service |

## Provisional architecture recommendation

1. Keep SEC EDGAR as the authoritative source for filed financial facts, filings, ownership and insider reports wherever the required records can be collected directly.
2. Use OpenFIGI only as an identifier-resolution aid. Treat its output as a candidate mapping, not proof of issuer identity; persist exchange, instrument type, mapping query and response.
3. Use FRED only for macro series. Record series ID, observation date, release/vintage context where available, units, notes and the applicable series licence.
4. Evaluate Distill Markets as the first optional supplement for a personal-research workflow, because its free tier appears to overlap with several Greenwald source families. Do not depend on it until the personal-use grant and no-redistribution boundary are confirmed against the intended deployment.
5. Keep Alpha Vantage as a fallback for selected price endpoints, contingent on written/official confirmation of open-source quota eligibility and the intended use being permitted.
6. Treat FMP as a non-preferred alternative: its advertised free quota is real, but its current terms are especially restrictive for building or operating a reusable application/data archive.

## Approval questions before G-AUTO-04 implementation

The provider-neutral adapter contract can be specified, but no provider should be wired into the production case pipeline until these points are explicit:

- Intended use: strictly one individual's own research/capital, or use by other people/a business?
- Distribution: will the application, reports, cached data, derived datasets or provider responses be made available to anyone else?
- Market-data scope: US equities only initially, or international securities too?
- Required price history and freshness: end-of-day only, delayed, or real-time; and how many years?
- Persistence: may raw provider responses be retained, and for how long, under each provider's terms?
- Credentials and quotas: who owns each API key, how are per-provider limits enforced, and what is the fallback when the free quota is exhausted?

## Adapter acceptance criteria (provider-neutral)

- Preserve provider, endpoint, query, retrieval timestamp, source URL/identifier, response hash, licence/grant label and any provider-supplied as-of/vintage timestamp.
- Preserve raw response bytes separately from normalized values where terms permit storage; otherwise retain only permitted references and hashes.
- Normalize dates, currencies, units, share counts, exchanges and instrument identifiers explicitly; never silently infer missing dimensions.
- Distinguish reported/as-filed values, provider-normalized values, derived values and analyst adjustments.
- Apply provider-specific rate limiting, retries, backoff, caching and quota accounting; do not parallelize SEC calls.
- Use deterministic fixtures and offline adapter tests; never make normal CI depend on a provider's live service.
- Enforce licensing and storage constraints in code/configuration, not only in documentation.
- Report source conflicts and gaps; never silently prefer an external provider over an original filing.

This note is a free-tier candidate review, not legal advice or an approval to use any provider.
