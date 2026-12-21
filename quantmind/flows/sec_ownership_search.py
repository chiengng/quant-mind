"""Cross-filer SEC beneficial-ownership search flow."""

from urllib.parse import urlencode

from quantmind.configs.sec_ownership_search import (
    SecBeneficialOwnershipSearchCfg,
)
from quantmind.preprocess.sec_edgar import (
    SecEdgarClient,
    SecFiling,
    SecIssuer,
)
from quantmind.preprocess.sec_ownership_search import (
    SEC_EFTS_SEARCH_URL,
    SecOwnershipCandidateDocument,
    SecOwnershipCandidateDocumentsCollection,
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


async def collect_sec_beneficial_ownership_documents(
    issuer: SecIssuer,
    search: SecOwnershipSearchCollection,
    *,
    cfg: SecBeneficialOwnershipSearchCfg,
) -> SecOwnershipCandidateDocumentsCollection:
    """Download each bounded SEC Archives document returned by ownership search.

    The downloaded file's own SHA-256 is stored on the filing document, while
    the original EFTS response hash remains on the search hit. These are
    distinct artifacts. A match remains a candidate; the downloader does not
    verify that the filing's subject issuer or security class is the target.
    """
    selected = search.hits[: cfg.max_candidate_documents]
    warnings = list(search.warnings)
    if len(search.hits) > len(selected):
        warnings.append(
            f"Downloaded {len(selected)} of {len(search.hits)} ownership "
            "search hits because max_candidate_documents limits acquisition."
        )
    documents: list[SecOwnershipCandidateDocument] = []
    async with SecEdgarClient(
        user_agent=cfg.user_agent,
        timeout=cfg.timeout_seconds,
        max_bytes=max(cfg.max_response_bytes, cfg.max_candidate_document_bytes),
        min_interval=cfg.min_request_interval_seconds,
    ) as client:
        for hit in selected:
            try:
                filing = SecFiling(
                    cik=hit.filer_cik,
                    accession_number=hit.accession_number,
                    form=hit.form,
                    filing_date=hit.filing_date,
                    report_date=hit.report_date,
                    primary_document=hit.filename,
                    primary_doc_description=hit.document_description,
                )
                document = await client.get_filing_document(
                    filing,
                    max_bytes=cfg.max_candidate_document_bytes,
                )
            except Exception as exc:
                warnings.append(
                    f"{hit.accession_number}/{hit.filename}: original SEC "
                    f"document download failed ({type(exc).__name__}: {exc})."
                )
                continue
            documents.append(
                SecOwnershipCandidateDocument(
                    search_hit=hit,
                    document=document,
                )
            )
    if search.hits and not documents:
        warnings.append(
            "No original Schedule 13D/G candidate documents were successfully "
            "downloaded; search hits remain available as metadata candidates."
        )
    return SecOwnershipCandidateDocumentsCollection(
        issuer=issuer,
        documents=tuple(documents),
        warnings=tuple(dict.fromkeys(warnings)),
    )


__all__ = [
    "collect_sec_beneficial_ownership_documents",
    "search_sec_beneficial_ownership",
]
