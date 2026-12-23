"""Public deterministic SEC financial and filing-document collection flows."""

import hashlib

from quantmind.configs.sec_edgar import (
    SecFilingArchiveCfg,
    SecFilingDocumentsCfg,
    SecFinancialsCfg,
    SecFinancialStatementNotesCfg,
    SecForm13FCfg,
    SecInlineXbrlCfg,
    SecInsiderTransactionsCfg,
    SecTaxonomyCfg,
    SecXbrlInstanceCfg,
)
from quantmind.flows.sec_dataset_discovery import discover_sec_dataset_archives
from quantmind.preprocess.sec_edgar import (
    SecEdgarClient,
    SecFilingArchiveCollection,
    SecFilingDocument,
    SecFilingDocuments,
    SecFinancials,
    SecInlineXbrlCollection,
    SecIssuer,
    SecSource,
    SecTaxonomyCollection,
    SecXbrlInstanceCollection,
    SecXbrlInstanceDocument,
)
from quantmind.preprocess.sec_financial_statement_notes import (
    SecFinancialStatementNotesCollection,
    SecFinancialStatementNotesDataset,
    parse_sec_financial_statement_notes_archive,
)
from quantmind.preprocess.sec_ownership_datasets import (
    SecForm13FCollection,
    SecForm13FDataset,
    SecInsiderTransactionsCollection,
    SecInsiderTransactionsDataset,
    normalize_cusips,
    parse_sec_form13f_archive,
    parse_sec_insider_transactions_archive,
)
from quantmind.preprocess.sec_xbrl_instance import (
    extract_xbrl_instance_members,
    parse_xbrl_instance,
)


async def collect_sec_financial_statement_notes(
    ticker_or_cik: str, *, cfg: SecFinancialStatementNotesCfg
) -> SecFinancialStatementNotesCollection:
    """Collect SEC Financial Statement and Notes tables for one issuer.

    Each configured URL must identify an official SEC ZIP period archive.
    Downloading is streamed to a bounded disk file, and TSV rows are filtered
    to the target CIK's selected accessions before being returned.
    """
    token = ticker_or_cik.strip()
    if not token:
        raise ValueError("ticker_or_cik must not be empty")
    async with SecEdgarClient(
        user_agent=cfg.user_agent,
        timeout=cfg.timeout_seconds,
        max_bytes=cfg.max_response_bytes,
        min_interval=cfg.min_request_interval_seconds,
    ) as client:
        if token.isdigit() and len(token) <= 10:
            cik = token.zfill(10)
            issuer = SecIssuer(cik=cik, name=f"CIK {cik}")
        else:
            issuer = await client.resolve_ticker(token)

        datasets: list[SecFinancialStatementNotesDataset] = []
        warnings: list[str] = []
        discovery_sources: tuple[SecSource, ...] = ()
        dataset_urls = cfg.dataset_urls
        if not dataset_urls:
            discovery = await discover_sec_dataset_archives(
                client,
                dataset_kind="financial_statement_notes",
                start_date=cfg.start_date,
                end_date=cfg.end_date,
                max_archives=cfg.max_period_archives,
            )
            dataset_urls = discovery.selected_urls
            discovery_sources = (discovery.index_source,)
            warnings.extend(discovery.warnings)
        accession_sources: dict[str, str] = {}
        for url in dataset_urls:
            (
                archive_file,
                source,
            ) = await client.get_sec_financial_statement_notes_archive(
                url, max_bytes=cfg.max_dataset_bytes
            )
            try:
                tables, accession_count, parse_warnings = (
                    parse_sec_financial_statement_notes_archive(
                        archive_file,
                        issuer,
                        forms=cfg.forms,
                        start_date=cfg.start_date,
                        end_date=cfg.end_date,
                        max_rows_per_table=cfg.max_rows_per_table,
                        max_archive_entries=cfg.max_dataset_entries,
                        max_uncompressed_bytes=(
                            cfg.max_dataset_uncompressed_bytes
                        ),
                    )
                )
            finally:
                archive_file.close()
            dataset = SecFinancialStatementNotesDataset(
                source=source,
                accession_count=accession_count,
                tables=tables,
                warnings=parse_warnings,
            )
            datasets.append(dataset)
            label = source.url.rsplit("/", 1)[-1]
            warnings.extend(f"{label}: {warning}" for warning in parse_warnings)
            sub_table = dataset.table("sub")
            if sub_table is not None:
                for row in sub_table.rows:
                    accession = row.get("adsh")
                    if not accession:
                        continue
                    previous = accession_sources.get(accession)
                    if previous is not None:
                        warnings.append(
                            f"Accession {accession} appears in multiple selected "
                            f"SEC data sets ({previous}, {label}); both as-filed "
                            "records have been retained."
                        )
                    else:
                        accession_sources[accession] = label

        if not any(dataset.accession_count for dataset in datasets):
            warnings.append(
                "No selected SEC Financial Statement and Notes archive "
                "contained matching issuer submissions."
            )
        return SecFinancialStatementNotesCollection(
            issuer=issuer,
            datasets=tuple(datasets),
            warnings=tuple(dict.fromkeys(warnings)),
            discovery_sources=discovery_sources,
        )


async def collect_sec_insider_transactions(
    ticker_or_cik: str, *, cfg: SecInsiderTransactionsCfg
) -> SecInsiderTransactionsCollection:
    """Collect global Forms 3/4/5 data for one issuer CIK.

    The SEC ownership data set is filed by reporting owners but includes the
    issuer CIK in SUBMISSION. This flow therefore filters that global data set
    by issuer CIK, then joins every related table by ACCESSION_NUMBER.
    """
    token = ticker_or_cik.strip()
    if not token:
        raise ValueError("ticker_or_cik must not be empty")
    async with SecEdgarClient(
        user_agent=cfg.user_agent,
        timeout=cfg.timeout_seconds,
        max_bytes=cfg.max_response_bytes,
        min_interval=cfg.min_request_interval_seconds,
    ) as client:
        if token.isdigit() and len(token) <= 10:
            cik = token.zfill(10)
            issuer = SecIssuer(cik=cik, name=f"CIK {cik}")
        else:
            issuer = await client.resolve_ticker(token)

        datasets: list[SecInsiderTransactionsDataset] = []
        warnings: list[str] = []
        discovery_sources: tuple[SecSource, ...] = ()
        dataset_urls = cfg.dataset_urls
        if not dataset_urls:
            discovery = await discover_sec_dataset_archives(
                client,
                dataset_kind="insider_transactions",
                start_date=cfg.start_date,
                end_date=cfg.end_date,
                max_archives=cfg.max_period_archives,
            )
            dataset_urls = discovery.selected_urls
            discovery_sources = (discovery.index_source,)
            warnings.extend(discovery.warnings)
        accession_sources: dict[str, str] = {}
        for url in dataset_urls:
            (
                archive_file,
                source,
            ) = await client.get_sec_insider_transactions_archive(
                url, max_bytes=cfg.max_dataset_bytes
            )
            try:
                tables, accession_count, parse_warnings = (
                    parse_sec_insider_transactions_archive(
                        archive_file,
                        issuer,
                        forms=cfg.forms,
                        start_date=cfg.start_date,
                        end_date=cfg.end_date,
                        max_rows_per_table=cfg.max_rows_per_table,
                        max_archive_entries=cfg.max_dataset_entries,
                        max_uncompressed_bytes=(
                            cfg.max_dataset_uncompressed_bytes
                        ),
                    )
                )
            finally:
                archive_file.close()
            dataset = SecInsiderTransactionsDataset(
                source=source,
                issuer=issuer,
                accession_count=accession_count,
                tables=tables,
                warnings=parse_warnings,
            )
            datasets.append(dataset)
            label = source.url.rsplit("/", 1)[-1]
            warnings.extend(f"{label}: {warning}" for warning in parse_warnings)
            submission = dataset.table("submission")
            if submission is not None:
                for row in submission.rows:
                    accession = row.get("accession_number")
                    if not accession:
                        continue
                    previous = accession_sources.get(accession)
                    if previous is not None:
                        warnings.append(
                            f"Accession {accession} appears in multiple selected "
                            f"SEC insider data sets ({previous}, {label}); both "
                            "as-filed records have been retained."
                        )
                    else:
                        accession_sources[accession] = label
        if not any(dataset.accession_count for dataset in datasets):
            warnings.append(
                "No selected Form 345 archive contained matching issuer "
                "submissions."
            )
        return SecInsiderTransactionsCollection(
            issuer=issuer,
            datasets=tuple(datasets),
            warnings=tuple(dict.fromkeys(warnings)),
            discovery_sources=discovery_sources,
        )


async def collect_sec_form13f_holdings(
    cusips: tuple[str, ...], *, cfg: SecForm13FCfg
) -> SecForm13FCollection:
    """Collect SEC Form 13F holdings rows matching one or more CUSIPs.

    Form 13F submissions are filed by institutional managers, not by the
    company whose shares they report. A CUSIP crosswalk must therefore be
    supplied by the caller; this flow does not infer a security CUSIP from a
    ticker or issuer CIK.
    """
    normalized_cusips = normalize_cusips(cusips)
    async with SecEdgarClient(
        user_agent=cfg.user_agent,
        timeout=cfg.timeout_seconds,
        max_bytes=cfg.max_response_bytes,
        min_interval=cfg.min_request_interval_seconds,
    ) as client:
        datasets: list[SecForm13FDataset] = []
        warnings: list[str] = []
        discovery_sources: tuple[SecSource, ...] = ()
        dataset_urls = cfg.dataset_urls
        if not dataset_urls:
            discovery = await discover_sec_dataset_archives(
                client,
                dataset_kind="form13f",
                start_date=cfg.start_date,
                end_date=cfg.end_date,
                max_archives=cfg.max_period_archives,
            )
            dataset_urls = discovery.selected_urls
            discovery_sources = (discovery.index_source,)
            warnings.extend(discovery.warnings)
        accession_sources: dict[str, str] = {}
        for url in dataset_urls:
            archive_file, source = await client.get_sec_form13f_archive(
                url, max_bytes=cfg.max_dataset_bytes
            )
            try:
                tables, accession_count, parse_warnings = (
                    parse_sec_form13f_archive(
                        archive_file,
                        normalized_cusips,
                        forms=cfg.forms,
                        start_date=cfg.start_date,
                        end_date=cfg.end_date,
                        max_rows_per_table=cfg.max_rows_per_table,
                        max_archive_entries=cfg.max_dataset_entries,
                        max_uncompressed_bytes=cfg.max_dataset_uncompressed_bytes,
                    )
                )
            finally:
                archive_file.close()
            dataset = SecForm13FDataset(
                source=source,
                cusips=normalized_cusips,
                accession_count=accession_count,
                tables=tables,
                warnings=parse_warnings,
            )
            datasets.append(dataset)
            label = source.url.rsplit("/", 1)[-1]
            warnings.extend(f"{label}: {warning}" for warning in parse_warnings)
            submission = dataset.table("submission")
            if submission is not None:
                for row in submission.rows:
                    accession = row.get("accession_number")
                    if not accession:
                        continue
                    previous = accession_sources.get(accession)
                    if previous is not None:
                        warnings.append(
                            f"Accession {accession} appears in multiple selected "
                            f"SEC Form 13F data sets ({previous}, {label}); both "
                            "as-filed records have been retained."
                        )
                    else:
                        accession_sources[accession] = label
        if not any(dataset.accession_count for dataset in datasets):
            warnings.append(
                "No selected Form 13F archive contained holdings matching the "
                "requested CUSIPs."
            )
        return SecForm13FCollection(
            cusips=normalized_cusips,
            datasets=tuple(datasets),
            warnings=tuple(dict.fromkeys(warnings)),
            discovery_sources=discovery_sources,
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
