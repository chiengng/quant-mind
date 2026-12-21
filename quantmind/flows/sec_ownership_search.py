"""Cross-filer SEC beneficial-ownership search flow."""

from urllib.parse import urlencode

from quantmind.configs.sec_edgar import SecFilingArchiveCfg
from quantmind.configs.sec_ownership_search import (
    SecBeneficialOwnershipSearchCfg,
)
from quantmind.preprocess.sec_edgar import (
    SecEdgarClient,
    SecFiling,
    SecFilingArchive,
    SecFilingDocument,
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
    archive_cfg: SecFilingArchiveCfg,
) -> SecOwnershipCandidateDocumentsCollection:
    """Acquire each bounded 13D/G candidate filing and its accession-folder files.

    The SEC Archives accession manifest, original primary document and
    supporting exhibits are retrieved under the supplied filing-archive
    limits. Every artifact has its own source hash. Search-response hashes
    remain distinct from all downloaded filing artifacts. A match remains a
    cross-filer candidate until its subject issuer/security is verified.
    """
    if cfg.user_agent.strip() != archive_cfg.user_agent.strip():
        raise ValueError(
            "ownership search and candidate archive configs must use the same "
            "SEC contact User-Agent"
        )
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
        timeout=archive_cfg.timeout_seconds,
        max_bytes=max(
            archive_cfg.max_response_bytes,
            archive_cfg.max_artifact_bytes,
            cfg.max_candidate_document_bytes,
        ),
        min_interval=archive_cfg.min_request_interval_seconds,
    ) as client:
        for hit in selected:
            filing = SecFiling(
                cik=hit.filer_cik,
                accession_number=hit.accession_number,
                form=hit.form,
                filing_date=hit.filing_date,
                report_date=hit.report_date,
                primary_document=hit.filename,
                primary_doc_description=hit.document_description,
            )
            archive: SecFilingArchive | None = None
            try:
                archive = await client.get_filing_archive(
                    filing,
                    max_artifacts=archive_cfg.max_artifacts,
                    max_manifest_entries=archive_cfg.max_manifest_entries,
                    max_artifact_bytes=min(
                        archive_cfg.max_artifact_bytes,
                        cfg.max_candidate_document_bytes,
                    ),
                    max_total_artifact_bytes=archive_cfg.max_total_artifact_bytes,
                    max_archive_entries=archive_cfg.max_archive_entries,
                    max_archive_uncompressed_bytes=(
                        archive_cfg.max_archive_uncompressed_bytes
                    ),
                    retain_raw_content=archive_cfg.retain_raw_content,
                )
                warnings.extend(
                    f"{hit.accession_number}: {warning}"
                    for warning in archive.warnings
                )
            except Exception as exc:
                warnings.append(
                    f"{hit.accession_number}: SEC accession-folder inventory "
                    f"failed ({type(exc).__name__}: {exc}); primary document "
                    "retrieval will be attempted separately."
                )

            document: SecFilingDocument | None = None
            if archive is not None:
                primary = next(
                    (
                        artifact
                        for artifact in archive.artifacts
                        if artifact.is_primary
                    ),
                    None,
                )
                if (
                    primary is not None
                    and primary.content.strip()
                    and primary.source is not None
                ):
                    document = SecFilingDocument(
                        filing=filing,
                        content=primary.content,
                        content_type=primary.content_type or "text/html",
                        source=primary.source,
                    )
            if document is None:
                try:
                    document = await client.get_filing_document(
                        filing,
                        max_bytes=cfg.max_candidate_document_bytes,
                    )
                except Exception as exc:
                    warnings.append(
                        f"{hit.accession_number}/{hit.filename}: original SEC "
                        f"primary document download failed "
                        f"({type(exc).__name__}: {exc})."
                    )
            if document is None and archive is None:
                continue
            documents.append(
                SecOwnershipCandidateDocument(
                    search_hit=hit,
                    document=document,
                    archive=archive,
                )
            )
    if search.hits and not documents:
        warnings.append(
            "No original Schedule 13D/G filing folders or primary documents "
            "were successfully downloaded; search hits remain available as "
            "metadata candidates."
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
