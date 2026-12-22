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
    SecSource,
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
    """Acquire filing metadata, primary docs, matched files and 13D/G exhibits.

    EFTS returns individual matching documents, which may be exhibits rather
    than the filing's primary document. Resolve each accession against the
    reporting filer's SEC submissions history first. Keep the primary filing
    document and the exact search-hit document as separate records when they
    differ. The SEC accession folder is then downloaded with bounded limits.
    All results remain cross-filer candidates until the filing's subject issuer
    and security are verified.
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

    # Resolve each reporting filer's SEC submissions once for the selected
    # hit date range. The resulting submissions JSON and history shards are
    # retained as provenance for primary-document name resolution.
    hits_by_filer: dict[str, list[SecOwnershipSearchHit]] = {}
    for hit in selected:
        hits_by_filer.setdefault(hit.filer_cik, []).append(hit)

    filing_by_accession: dict[str, SecFiling] = {}
    sources_by_filer: dict[str, tuple[SecSource, ...]] = {}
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
        for filer_cik, filer_hits in hits_by_filer.items():
            forms = tuple(dict.fromkeys(hit.form for hit in filer_hits))
            start_date = min(hit.filing_date for hit in filer_hits)
            end_date = max(hit.filing_date for hit in filer_hits)
            try:
                _, filings, submission_sources = await client.get_filings(
                    filer_cik,
                    forms=forms,
                    start_date=start_date,
                    end_date=end_date,
                )
            except Exception as exc:
                warnings.append(
                    f"CIK {filer_cik}: SEC submission metadata lookup failed "
                    f"({type(exc).__name__}: {exc}); matched document filenames "
                    "will not be assumed to be primary."
                )
                sources_by_filer[filer_cik] = ()
                continue
            sources_by_filer[filer_cik] = submission_sources
            for filing in filings:
                filing_by_accession[filing.accession_number] = filing

        documents: list[SecOwnershipCandidateDocument] = []
        archive_cache: dict[tuple[str, str], SecFilingArchive | None] = {}
        primary_document_cache: dict[
            tuple[str, str], SecFilingDocument | None
        ] = {}
        for hit in selected:
            filing = filing_by_accession.get(hit.accession_number)
            primary_document_resolved = (
                filing is not None
                and filing.cik.zfill(10) == hit.filer_cik.zfill(10)
                and filing.form == hit.form
            )
            if not primary_document_resolved:
                filing = SecFiling(
                    cik=hit.filer_cik,
                    accession_number=hit.accession_number,
                    form=hit.form,
                    filing_date=hit.filing_date,
                    report_date=hit.report_date,
                    primary_document=hit.filename,
                    primary_doc_description=hit.document_description,
                )
                warnings.append(
                    f"{hit.accession_number}: SEC submissions did not resolve "
                    "the primary document; the EFTS-matched file is retained "
                    "separately and is not assumed to be primary."
                )
            assert filing is not None

            accession_key = (hit.filer_cik, hit.accession_number)
            if accession_key not in archive_cache:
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
                        primary_document_is_known=primary_document_resolved,
                    )
                    warnings.extend(
                        f"{hit.accession_number}: {warning}"
                        for warning in archive.warnings
                    )
                except Exception as exc:
                    warnings.append(
                        f"{hit.accession_number}: SEC accession-folder inventory "
                        f"failed ({type(exc).__name__}: {exc}); individual document "
                        "retrieval will be attempted separately."
                    )
                archive_cache[accession_key] = archive
            archive = archive_cache[accession_key]

            if accession_key not in primary_document_cache:
                primary_document: SecFilingDocument | None = None
                if archive is not None and primary_document_resolved:
                    primary_artifact = next(
                        (
                            artifact
                            for artifact in archive.artifacts
                            if artifact.is_primary
                        ),
                        None,
                    )
                    if (
                        primary_artifact is not None
                        and primary_artifact.content.strip()
                        and primary_artifact.source is not None
                    ):
                        primary_document = SecFilingDocument(
                            filing=filing,
                            content=primary_artifact.content,
                            content_type=(
                                primary_artifact.content_type or "text/html"
                            ),
                            source=primary_artifact.source,
                        )
                if primary_document_resolved and primary_document is None:
                    try:
                        primary_document = await client.get_filing_document(
                            filing,
                            max_bytes=cfg.max_candidate_document_bytes,
                        )
                    except Exception as exc:
                        warnings.append(
                            f"{hit.accession_number}: original primary SEC filing "
                            f"document download failed "
                            f"({type(exc).__name__}: {exc})."
                        )
                primary_document_cache[accession_key] = primary_document
            primary_document = primary_document_cache[accession_key]

            matched_document: SecFilingDocument | None = None
            if archive is not None:
                matched_artifact = next(
                    (
                        artifact
                        for artifact in archive.artifacts
                        if artifact.filename == hit.filename
                    ),
                    None,
                )
                if (
                    matched_artifact is not None
                    and matched_artifact.content.strip()
                    and matched_artifact.source is not None
                ):
                    matched_document = SecFilingDocument(
                        filing=SecFiling(
                            cik=hit.filer_cik,
                            accession_number=hit.accession_number,
                            form=hit.form,
                            filing_date=hit.filing_date,
                            report_date=hit.report_date,
                            primary_document=hit.filename,
                            primary_doc_description=hit.document_description,
                        ),
                        content=matched_artifact.content,
                        content_type=matched_artifact.content_type
                        or "text/html",
                        source=matched_artifact.source,
                    )
            if matched_document is None and (
                primary_document is None
                or primary_document.source.url != hit.document_url
            ):
                matched_filing = SecFiling(
                    cik=hit.filer_cik,
                    accession_number=hit.accession_number,
                    form=hit.form,
                    filing_date=hit.filing_date,
                    report_date=hit.report_date,
                    primary_document=hit.filename,
                    primary_doc_description=hit.document_description,
                )
                try:
                    matched_document = await client.get_filing_document(
                        matched_filing,
                        max_bytes=cfg.max_candidate_document_bytes,
                    )
                except Exception as exc:
                    warnings.append(
                        f"{hit.accession_number}/{hit.filename}: EFTS-matched "
                        "SEC document download failed "
                        f"({type(exc).__name__}: {exc})."
                    )
            if (
                archive is None
                and primary_document is None
                and matched_document is None
            ):
                continue
            documents.append(
                SecOwnershipCandidateDocument(
                    search_hit=hit,
                    filing=filing,
                    primary_document=primary_document,
                    matched_document=matched_document,
                    archive=archive,
                    submission_sources=sources_by_filer.get(hit.filer_cik, ()),
                    primary_document_resolved=primary_document_resolved,
                )
            )
    if search.hits and not documents:
        warnings.append(
            "No original Schedule 13D/G filing folders or individual documents "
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
