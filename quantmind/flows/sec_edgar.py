"""Public deterministic SEC financial and filing-document collection flows."""

from quantmind.configs.sec_edgar import (
    SecFilingArchiveCfg,
    SecFilingDocumentsCfg,
    SecFinancialsCfg,
    SecInlineXbrlCfg,
    SecTaxonomyCfg,
)
from quantmind.preprocess.sec_edgar import (
    SecEdgarClient,
    SecFilingArchiveCollection,
    SecFilingDocument,
    SecFilingDocuments,
    SecFinancials,
    SecInlineXbrlCollection,
    SecTaxonomyCollection,
)


async def collect_sec_financials(
    ticker_or_cik: str, *, cfg: SecFinancialsCfg
) -> SecFinancials:
    """Collect SEC filing metadata and standard Company Facts for one issuer."""
    async with SecEdgarClient(
        user_agent=cfg.user_agent,
        timeout=cfg.timeout_seconds,
        max_bytes=cfg.max_response_bytes,
        min_interval=cfg.min_request_interval_seconds,
    ) as client:
        return await client.collect(
            ticker_or_cik,
            forms=cfg.forms,
            start_date=cfg.start_date,
            end_date=cfg.end_date,
        )


async def collect_sec_filing_documents(
    ticker_or_cik: str, *, cfg: SecFilingDocumentsCfg
) -> SecFilingDocuments:
    """Retrieve a bounded set of primary filing documents as Markdown.

    Filing metadata is fetched first; only the configured maximum number of
    matching documents are downloaded. HTML tables are retained where the
    extractor can represent them. Each SHA-256 covers original response bytes.
    """
    async with SecEdgarClient(
        user_agent=cfg.user_agent,
        timeout=cfg.timeout_seconds,
        max_bytes=cfg.max_response_bytes,
        min_interval=cfg.min_request_interval_seconds,
    ) as client:
        issuer, filings, sources = await client.get_filings(
            ticker_or_cik,
            forms=cfg.forms,
            start_date=cfg.start_date,
            end_date=cfg.end_date,
        )
        selected = filings[: cfg.max_documents]
        documents: list[SecFilingDocument] = []
        for filing in selected:
            documents.append(
                await client.get_filing_document(
                    filing, max_bytes=cfg.max_document_bytes
                )
            )
        warnings = []
        if not filings:
            warnings.append(
                "No filings matched the requested forms/date range."
            )
        if len(filings) > len(selected):
            warnings.append(
                f"Fetched {len(selected)} of {len(filings)} matching filings "
                "because max_documents limits this collection."
            )
        return SecFilingDocuments(
            issuer=issuer,
            documents=tuple(documents),
            sources=sources,
            warnings=tuple(warnings),
        )



async def collect_sec_filing_archive(
    ticker_or_cik: str, *, cfg: SecFilingArchiveCfg
) -> SecFilingArchiveCollection:
    """Inventory and extract all bounded documents in each selected filing folder.

    The accession manifest includes primary documents, exhibits and supporting
    data files. Retrieval and nested ZIP/XLSX expansion are separately bounded.
    """
    async with SecEdgarClient(
        user_agent=cfg.user_agent,
        timeout=cfg.timeout_seconds,
        max_bytes=cfg.max_response_bytes,
        min_interval=cfg.min_request_interval_seconds,
    ) as client:
        issuer, filings, submission_sources = await client.get_filings(
            ticker_or_cik,
            forms=cfg.forms,
            start_date=cfg.start_date,
            end_date=cfg.end_date,
        )
        selected = filings[: cfg.max_documents]
        documents = []
        for filing in selected:
            documents.append(
                await client.get_filing_archive(
                    filing,
                    max_artifacts=cfg.max_artifacts,
                    max_manifest_entries=cfg.max_manifest_entries,
                    max_artifact_bytes=cfg.max_artifact_bytes,
                    max_total_artifact_bytes=cfg.max_total_artifact_bytes,
                    max_archive_entries=cfg.max_archive_entries,
                    max_archive_uncompressed_bytes=(
                        cfg.max_archive_uncompressed_bytes
                    ),
                    retain_raw_content=cfg.retain_raw_content,
                )
            )
        warnings = []
        if not filings:
            warnings.append(
                "No filings matched the requested forms/date range."
            )
        if len(filings) > len(selected):
            warnings.append(
                f"Fetched {len(selected)} of {len(filings)} matching filings "
                "because max_documents limits this collection."
            )
        for document in documents:
            warnings.extend(
                f"{document.filing.accession_number}: {warning}"
                for warning in document.warnings
            )
        return SecFilingArchiveCollection(
            issuer=issuer,
            documents=tuple(documents),
            sources=tuple(
                [
                    *submission_sources,
                    *(
                        source
                        for document in documents
                        for source in (
                            document.manifest_source,
                            *(
                                artifact.source
                                for artifact in document.artifacts
                                if artifact.source is not None
                            ),
                        )
                    ),
                ]
            ),
            warnings=tuple(warnings),
        )


async def collect_sec_inline_xbrl(
    ticker_or_cik: str, *, cfg: SecInlineXbrlCfg
) -> SecInlineXbrlCollection:
    """Collect raw Inline XBRL facts, contexts and units from SEC filings.

    The operation downloads only the bounded primary filing documents and
    parses their original HTML/XHTML markup. It does not fetch Company Facts
    and does not infer accounting meaning or convert unsupported formats.
    """
    async with SecEdgarClient(
        user_agent=cfg.user_agent,
        timeout=cfg.timeout_seconds,
        max_bytes=cfg.max_response_bytes,
        min_interval=cfg.min_request_interval_seconds,
    ) as client:
        issuer, filings, submission_sources = await client.get_filings(
            ticker_or_cik,
            forms=cfg.forms,
            start_date=cfg.start_date,
            end_date=cfg.end_date,
        )
        selected = filings[: cfg.max_documents]
        documents = []
        for filing in selected:
            documents.append(
                await client.get_filing_inline_xbrl(
                    filing, max_bytes=cfg.max_document_bytes
                )
            )
        warnings = []
        if not filings:
            warnings.append(
                "No filings matched the requested forms/date range."
            )
        if len(filings) > len(selected):
            warnings.append(
                f"Fetched {len(selected)} of {len(filings)} matching filings "
                "because max_documents limits this collection."
            )
        for document in documents:
            warnings.extend(
                f"{document.filing.accession_number}: {warning}"
                for warning in document.data.warnings
            )
        return SecInlineXbrlCollection(
            issuer=issuer,
            documents=tuple(documents),
            sources=tuple(
                [
                    *submission_sources,
                    *(document.source for document in documents),
                ]
            ),
            warnings=tuple(warnings),
        )


async def collect_sec_taxonomy(
    ticker_or_cik: str, *, cfg: SecTaxonomyCfg
) -> SecTaxonomyCollection:
    """Collect local taxonomy concepts and relationships for SEC filings.

    Only schema and linkbase documents referenced from the filing's own SEC
    accession directory are retrieved. External taxonomy dependencies are
    left unresolved and reported in warnings.
    """
    async with SecEdgarClient(
        user_agent=cfg.user_agent,
        timeout=cfg.timeout_seconds,
        max_bytes=cfg.max_response_bytes,
        min_interval=cfg.min_request_interval_seconds,
    ) as client:
        issuer, filings, submission_sources = await client.get_filings(
            ticker_or_cik,
            forms=cfg.forms,
            start_date=cfg.start_date,
            end_date=cfg.end_date,
        )
        selected = filings[: cfg.max_documents]
        documents = []
        for filing in selected:
            documents.append(
                await client.get_filing_taxonomy(
                    filing,
                    max_document_bytes=cfg.max_document_bytes,
                    max_taxonomy_documents=cfg.max_taxonomy_documents,
                    max_taxonomy_document_bytes=(
                        cfg.max_taxonomy_document_bytes
                    ),
                    max_taxonomy_total_bytes=cfg.max_taxonomy_total_bytes,
                )
            )
        warnings = []
        if not filings:
            warnings.append(
                "No filings matched the requested forms/date range."
            )
        if len(filings) > len(selected):
            warnings.append(
                f"Fetched {len(selected)} of {len(filings)} matching filings "
                "because max_documents limits this collection."
            )
        for document in documents:
            warnings.extend(
                f"{document.filing.accession_number}: {warning}"
                for warning in document.data.warnings
            )
        return SecTaxonomyCollection(
            issuer=issuer,
            documents=tuple(documents),
            sources=tuple(
                [
                    *submission_sources,
                    *(
                        source
                        for document in documents
                        for source in (
                            document.source,
                            *document.taxonomy_sources,
                        )
                    ),
                ]
            ),
            warnings=tuple(warnings),
        )
