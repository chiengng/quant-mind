"""Cross-filer SEC beneficial-ownership search flow."""

from urllib.parse import urlencode

from quantmind.configs.sec_ownership_search import (
    SecBeneficialOwnershipSearchCfg,
)
from quantmind.preprocess.sec_edgar import SecEdgarClient
from quantmind.preprocess.sec_ownership_search import (
    SEC_EFTS_SEARCH_URL,
    SecOwnershipSearchCollection,
    SecOwnershipSearchHit,
    parse_sec_ownership_search_page,
)


async def search_sec_beneficial_ownership(
    ticker_or_cik: str, *, cfg: SecBeneficialOwnershipSearchCfg
) -> SecOwnershipSearchCollection:
    """Search EDGAR for Schedule 13D/G documents across all reporting filers.

    The query terms should include the issuer name and, where useful, ticker,
    CIK or security identifiers. This is candidate discovery, not definitive
    issuer association: search matches can be incidental and must be checked
    against the filing cover page and Item 2. EFTS is an undocumented SEC
    search endpoint, so all pages, queries and source hashes are retained.
    """
    async with SecEdgarClient(
        user_agent=cfg.user_agent,
        timeout=cfg.timeout_seconds,
        max_bytes=cfg.max_response_bytes,
        min_interval=cfg.min_request_interval_seconds,
    ) as client:
        issuer_token = ticker_or_cik.strip()
        if issuer_token.isdigit():
            issuer_name = f"CIK {issuer_token.zfill(10)}"
        else:
            issuer = await client.resolve_ticker(issuer_token)
            issuer_name = issuer.name

        queries = tuple(dict.fromkeys((issuer_name, *cfg.query_terms)))
        pages = []
        sources = []
        warnings = []
        unique: dict[tuple[str, str], SecOwnershipSearchHit] = {}
        for query in queries:
            for page_number in range(cfg.max_pages_per_query):
                offset = page_number * 100
                if len(unique) >= cfg.max_hits:
                    warnings.append(
                        f"Stopped at max_hits={cfg.max_hits}; "
                        "additional matches may exist."
                    )
                    break
                params = {
                    "q": query,
                    "forms": ",".join(cfg.forms),
                    "from": str(offset),
                    "size": "100",
                }
                if cfg.start_date is not None:
                    params["startdt"] = cfg.start_date.isoformat()
                if cfg.end_date is not None:
                    params["enddt"] = cfg.end_date.isoformat()
                url = f"{SEC_EFTS_SEARCH_URL}?{urlencode(params)}"
                payload, source = await client.get_json(url)
                sources.append(source)
                page = parse_sec_ownership_search_page(
                    payload, query=query, offset=offset, source=source
                )
                pages.append(page)
                for hit in page.hits:
                    unique.setdefault((hit.accession_number, hit.filename), hit)
                reached_query_window = (
                    page.total_relation == "gte"
                    and offset + len(page.hits) >= 10_000
                )
                if reached_query_window:
                    warnings.append(
                        "EFTS result window reached its 10,000-document ceiling; "
                        "partition the query by date or search term for more coverage."
                    )
                    break
                if len(unique) >= cfg.max_hits:
                    if offset + len(page.hits) < page.total:
                        warnings.append(
                            f"Stopped at max_hits={cfg.max_hits}; "
                            "additional matches may exist."
                        )
                    break
                if not page.hits or offset + len(page.hits) >= page.total:
                    break
                if page_number + 1 == cfg.max_pages_per_query:
                    warnings.append(
                        f"Reached max_pages_per_query={cfg.max_pages_per_query} "
                        f"for query {query!r}; additional matches may exist."
                    )
            if len(unique) >= cfg.max_hits:
                break

        if len(unique) >= cfg.max_hits and not any(
            "max_hits" in warning for warning in warnings
        ):
            warnings.append(
                f"Stopped at max_hits={cfg.max_hits}; "
                "additional matches may exist."
            )
        if not unique:
            warnings.append(
                "No Schedule 13D/G documents matched the supplied search terms."
            )
        if cfg.start_date is None or cfg.end_date is None:
            warnings.append(
                "Search date coverage is open-ended; EFTS only covers electronic "
                "filings indexed since 2001 and does not include paper submissions."
            )
        return SecOwnershipSearchCollection(
            queries=queries,
            pages=tuple(pages),
            hits=tuple(unique.values())[: cfg.max_hits],
            sources=tuple(sources),
            warnings=tuple(dict.fromkeys(warnings)),
        )
