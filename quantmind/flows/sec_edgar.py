"""Public deterministic SEC financial and filing-document collection flows."""

import hashlib

from quantmind.configs.sec_edgar import (
    SecFilingArchiveCfg,
    SecFilingDocumentsCfg,
    SecFinancialsCfg,
    SecInlineXbrlCfg,
    SecTaxonomyCfg,
    SecXbrlInstanceCfg,
)
from quantmind.preprocess.sec_edgar import (
    SecEdgarClient,
    SecFilingArchiveCollection,
    SecFilingDocument,
    SecFilingDocuments,
    SecFinancials,
    SecInlineXbrlCollection,
    SecSource,
    SecTaxonomyCollection,
    SecXbrlInstanceCollection,
    SecXbrlInstanceDocument,
)
from quantmind.preprocess.sec_xbrl_instance import (
    extract_xbrl_instance_members,
    parse_xbrl_instance,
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


async def collect_sec_xbrl_instances(
    ticker_or_cik: str, *, cfg: SecXbrlInstanceCfg
) -> SecXbrlInstanceCollection:
    """Extract native XBRL instance XML from accession files and XBRL ZIPs.

    The SEC accession archive is inventoried first. Only downloaded original
    bytes are parsed; ZIP member expansion and the total instance count remain
    separately bounded. Taxonomy schemas and linkbases are not treated as
    instance documents.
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
        documents: list[SecXbrlInstanceDocument] = []
        sources = list(submission_sources)
        warnings: list[str] = []
        if not filings:
            warnings.append(
                "No filings matched the requested forms/date range."
            )
        if len(filings) > len(selected):
            warnings.append(
                f"Fetched {len(selected)} of {len(filings)} matching filings "
                "because max_documents limits this collection."
            )

        for filing in selected:
            archive = await client.get_filing_archive(
                filing,
                max_artifacts=cfg.max_artifacts,
                max_manifest_entries=cfg.max_manifest_entries,
                max_artifact_bytes=cfg.max_artifact_bytes,
                max_total_artifact_bytes=cfg.max_total_artifact_bytes,
                max_archive_entries=cfg.max_archive_entries,
                max_archive_uncompressed_bytes=(
                    cfg.max_archive_uncompressed_bytes
                ),
                retain_raw_content=True,
            )
            sources.append(archive.manifest_source)
            warnings.extend(
                f"{filing.accession_number}: {item}"
                for item in archive.warnings
            )
            for artifact in archive.artifacts:
                if artifact.source is not None:
                    sources.append(artifact.source)
                if len(documents) >= cfg.max_instance_documents:
                    warnings.append(
                        "Native XBRL instance document limit reached; "
                        "remaining candidates were not parsed."
                    )
                    break
                raw = artifact.raw_content
                if raw is None:
                    continue

                lower_name = artifact.filename.lower()
                candidates: tuple[tuple[str, bytes], ...] = ()
                container_source = None
                if lower_name.endswith((".xml", ".xbrl")):
                    candidates = ((artifact.filename, raw),)
                elif lower_name.endswith(".zip"):
                    try:
                        candidates, package_warnings = (
                            extract_xbrl_instance_members(
                                raw,
                                max_entries=cfg.max_archive_entries,
                                max_uncompressed_bytes=(
                                    cfg.max_archive_uncompressed_bytes
                                ),
                            )
                        )
                    except ValueError as exc:
                        warnings.append(
                            f"{filing.accession_number}/{artifact.filename}: "
                            f"could not inspect XBRL ZIP: {exc}"
                        )
                        continue
                    warnings.extend(
                        f"{filing.accession_number}/{artifact.filename}: {item}"
                        for item in package_warnings
                    )
                    container_source = artifact.source
                else:
                    continue

                for member_name, member_raw in candidates:
                    if len(documents) >= cfg.max_instance_documents:
                        warnings.append(
                            "Native XBRL instance document limit reached; "
                            "remaining candidates were not parsed."
                        )
                        break
                    try:
                        data = parse_xbrl_instance(member_raw)
                    except ValueError as exc:
                        if "root element is not an XBRL instance" in str(exc):
                            continue
                        warnings.append(
                            f"{filing.accession_number}/{member_name}: "
                            f"XBRL instance parse failed: {exc}"
                        )
                        continue
                    if container_source is None:
                        source = artifact.source
                        if source is None:
                            warnings.append(
                                f"{filing.accession_number}/{member_name}: "
                                "instance source metadata is missing."
                            )
                            continue
                        filename = artifact.filename
                    else:
                        source = SecSource(
                            url=f"{container_source.url}!/{member_name}",
                            sha256=hashlib.sha256(member_raw).hexdigest(),
                            retrieved_at=container_source.retrieved_at,
                        )
                        filename = f"{artifact.filename}!/{member_name}"
                    if source not in sources:
                        sources.append(source)
                    documents.append(
                        SecXbrlInstanceDocument(
                            filing=filing,
                            filename=filename,
                            data=data,
                            source=source,
                            container_source=container_source,
                        )
                    )
                    warnings.extend(
                        f"{filing.accession_number}/{member_name}: {item}"
                        for item in data.warnings
                    )
            if len(documents) >= cfg.max_instance_documents:
                break

        if not documents:
            warnings.append(
                "No native XBRL instance XML documents were found in the "
                "selected filing archives."
            )
        return SecXbrlInstanceCollection(
            issuer=issuer,
            documents=tuple(documents),
            sources=tuple(sources),
            warnings=tuple(dict.fromkeys(warnings)),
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
