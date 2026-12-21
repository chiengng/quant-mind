"""Bounded live smoke test for the public SEC EDGAR API."""

import asyncio
import os
import sys
from datetime import date

from quantmind.configs.sec_edgar import (
    SecFilingArchiveCfg,
    SecFilingDocumentsCfg,
    SecFinancialsCfg,
    SecInlineXbrlCfg,
    SecTaxonomyCfg,
    SecXbrlInstanceCfg,
)
from quantmind.flows.sec_dataset_discovery import discover_sec_dataset_archives
from quantmind.flows.sec_edgar import (
    collect_sec_filing_archive,
    collect_sec_filing_documents,
    collect_sec_financials,
    collect_sec_inline_xbrl,
    collect_sec_taxonomy,
    collect_sec_xbrl_instances,
)
from quantmind.preprocess.sec_calculations import (
    check_inline_calculations,
    check_instance_calculations,
)
from quantmind.preprocess.sec_edgar import SecEdgarClient


async def main() -> int:
    """Run a bounded live SEC API smoke test with a configured contact identity."""
    user_agent = os.environ.get("SEC_USER_AGENT")
    if not user_agent:
        print(
            "ERROR: SEC_USER_AGENT is required; configure it as a GitHub "
            "Actions secret or set it in the local environment.",
            file=sys.stderr,
        )
        return 2
    cfg = SecFinancialsCfg(
        user_agent=user_agent,
        start_date=date(2023, 1, 1),
        end_date=date.today(),
        min_request_interval_seconds=0.12,
    )
    # Verify live discovery for each official DERA index before pulling
    # large source archives. These three HTML responses are independently
    # bounded, hashed and retained as provenance.
    async with SecEdgarClient(
        user_agent=user_agent,
        timeout=30.0,
        max_bytes=100_000_000,
        min_interval=0.12,
    ) as client:
        for dataset_kind in (
            "financial_statement_notes",
            "insider_transactions",
            "form13f",
        ):
            discovery = await discover_sec_dataset_archives(
                client,
                dataset_kind=dataset_kind,
                start_date=date(2025, 1, 1),
                end_date=date.today(),
                max_archives=48,
            )
            if not discovery.index_source.sha256:
                raise AssertionError(
                    f"{dataset_kind} index response is missing SHA-256"
                )
            if not discovery.selected_urls:
                raise AssertionError(
                    f"{dataset_kind} index returned no archives for the "
                    "bounded smoke-test period"
                )
            print(
                f"PASS: {dataset_kind} index: "
                f"{len(discovery.available_urls)} matching archives, "
                f"{len(discovery.selected_urls)} selected, "
                f"SHA-256 {discovery.index_source.sha256}"
            )

    result = await collect_sec_financials("AAPL", cfg=cfg)
    if not result.filings:
        raise AssertionError("AAPL returned no matching SEC filings")
    if not result.sources or any(
        not source.sha256 for source in result.sources
    ):
        raise AssertionError("SEC source hashes are missing")
    print(
        f"PASS: {result.issuer.name}: {len(result.filings)} filings, "
        f"{len(result.facts)} facts, "
        f"{len(result.normalized)} normalized metrics"
    )
    document_cfg = SecFilingDocumentsCfg(
        user_agent=user_agent,
        start_date=date(2023, 1, 1),
        end_date=date.today(),
        max_documents=1,
        max_document_bytes=30_000_000,
        min_request_interval_seconds=0.12,
    )
    document_result = await collect_sec_filing_documents(
        "AAPL", cfg=document_cfg
    )
    if not document_result.documents:
        raise AssertionError("AAPL returned no primary filing documents")
    document = document_result.documents[0]
    if len(document.content) < 1_000 or not document.source.sha256:
        raise AssertionError("SEC primary filing document extraction is empty")
    print(
        f"PASS: {document.filing.form} primary document: "
        f"{len(document.content)} characters, "
        f"SHA-256 {document.source.sha256}"
    )
    inline_cfg = SecInlineXbrlCfg(
        user_agent=user_agent,
        start_date=date(2023, 1, 1),
        end_date=date.today(),
        max_documents=1,
        max_document_bytes=30_000_000,
        min_request_interval_seconds=0.12,
    )
    inline_result = await collect_sec_inline_xbrl("AAPL", cfg=inline_cfg)
    if not inline_result.documents:
        raise AssertionError("AAPL returned no Inline XBRL documents")
    inline_document = inline_result.documents[0]
    inline_data = inline_document.data
    if (
        not inline_data.facts
        or not inline_data.contexts
        or not inline_data.units
    ):
        raise AssertionError(
            "SEC Inline XBRL extraction returned no facts, contexts or units"
        )
    numeric_facts = sum(
        fact.decimal_value is not None for fact in inline_data.facts
    )
    if numeric_facts == 0:
        raise AssertionError(
            "SEC Inline XBRL extraction returned no safely parsed numeric facts"
        )
    print(
        f"PASS: {inline_document.filing.form} Inline XBRL: "
        f"{len(inline_data.facts)} facts, "
        f"{len(inline_data.contexts)} contexts, "
        f"{len(inline_data.units)} units, "
        f"{len(inline_data.footnotes)} Inline footnotes, "
        f"{len(inline_data.relationships)} Inline relationships, "
        f"{len(inline_data.legacy_footnotes)} legacy footnotes, "
        f"{len(inline_data.legacy_footnote_locators)} legacy footnote "
        f"locators, "
        f"{len(inline_data.legacy_footnote_relationships)} legacy "
        f"footnote arcs, "
        f"{len(inline_data.tuples)} tuples, {numeric_facts} numeric values; "
        f"SHA-256 {inline_document.source.sha256}"
    )

    taxonomy_cfg = SecTaxonomyCfg(
        user_agent=user_agent,
        start_date=date(2023, 1, 1),
        end_date=date.today(),
        max_documents=1,
        max_taxonomy_documents=50,
        max_taxonomy_document_bytes=15_000_000,
        max_taxonomy_total_bytes=100_000_000,
        min_request_interval_seconds=0.12,
    )
    taxonomy_result = await collect_sec_taxonomy("AAPL", cfg=taxonomy_cfg)
    if not taxonomy_result.documents:
        raise AssertionError("AAPL returned no taxonomy collection result")
    taxonomy_document = taxonomy_result.documents[0]
    taxonomy_data = taxonomy_document.data
    if (
        not taxonomy_data.entry_schema_urls
        or not taxonomy_data.schema_urls
        or not taxonomy_data.concepts
    ):
        raise AssertionError(
            "SEC DTS extraction returned no entry schema or concepts"
        )
    if not taxonomy_data.relationships or not taxonomy_data.labels:
        raise AssertionError(
            "SEC taxonomy extraction returned no relationships or labels"
        )
    if not taxonomy_document.taxonomy_sources or any(
        not source.sha256 for source in taxonomy_document.taxonomy_sources
    ):
        raise AssertionError("SEC taxonomy source hashes are missing")
    if len(taxonomy_document.taxonomy_sources) != (
        len(taxonomy_data.schema_urls) + len(taxonomy_data.linkbase_urls)
    ):
        raise AssertionError(
            "DTS source metadata does not match retrieved files"
        )
    relationship_counts: dict[str, int] = {}
    for relationship in taxonomy_data.relationships:
        key = f"{relationship.network}:{relationship.arcrole}"
        relationship_counts[key] = relationship_counts.get(key, 0) + 1
    inline_calculations = check_inline_calculations(taxonomy_data, inline_data)
    inline_check_counts: dict[str, int] = {}
    for network in inline_calculations.networks:
        for check in network.checks:
            inline_check_counts[check.status] = (
                inline_check_counts.get(check.status, 0) + 1
            )
    inline_check_count = sum(inline_check_counts.values())
    calculation_label = "PASS" if inline_check_count else "WARN"
    print(
        f"{calculation_label}: Inline XBRL calculation diagnostics: "
        f"{inline_check_count} parent checks, "
        f"statuses={inline_check_counts}, "
        f"relationship arcs={relationship_counts}, "
        f"warnings={len(inline_calculations.warnings)}"
    )
    print(
        f"PASS: {taxonomy_document.filing.form} DTS: "
        f"{len(taxonomy_data.entry_schema_urls)} entry schemas, "
        f"{len(taxonomy_data.schema_urls)} total schemas, "
        f"{len(taxonomy_data.linkbase_urls)} linkbases, "
        f"{len(taxonomy_data.concepts)} concepts, "
        f"{len(taxonomy_data.relationships)} relationships, "
        f"{len(taxonomy_data.labels)} labels, "
        f"{len(taxonomy_data.role_definitions)} role types, "
        f"{len(taxonomy_data.arcrole_definitions)} arcrole types, "
        f"{len(taxonomy_data.references)} reference resources, "
        f"{len(taxonomy_data.relationship_networks)} relationship networks, "
        f"{len(taxonomy_data.dimensional_relationship_sets)} dimensional sets, "
        f"{len(taxonomy_data.unresolved_references)} unresolved references"
    )

    archive_cfg = SecFilingArchiveCfg(
        user_agent=user_agent,
        start_date=date(2023, 1, 1),
        end_date=date.today(),
        max_documents=1,
        max_artifacts=25,
        max_manifest_entries=5_000,
        max_artifact_bytes=30_000_000,
        max_total_artifact_bytes=150_000_000,
        max_archive_entries=2_000,
        max_archive_uncompressed_bytes=150_000_000,
        min_request_interval_seconds=0.12,
    )
    archive_result = await collect_sec_filing_archive("AAPL", cfg=archive_cfg)
    if not archive_result.documents:
        raise AssertionError("AAPL returned no filing archive extraction")
    archive_document = archive_result.documents[0]
    primary_artifacts = [
        artifact
        for artifact in archive_document.artifacts
        if artifact.is_primary
    ]
    if (
        archive_document.listed_file_count < 1
        or not primary_artifacts
        or primary_artifacts[0].source is None
        or not primary_artifacts[0].source.sha256
        or not primary_artifacts[0].content
    ):
        raise AssertionError(
            "SEC filing archive did not extract and hash the primary document"
        )
    extracted_count = sum(
        bool(artifact.content) for artifact in archive_document.artifacts
    )
    status_counts: dict[str, int] = {}
    for artifact in archive_document.artifacts:
        status_counts[artifact.extraction_status] = (
            status_counts.get(artifact.extraction_status, 0) + 1
        )
    print(
        f"PASS: {archive_document.filing.form} accession archive: "
        f"{archive_document.listed_file_count} files listed, "
        f"{len(archive_document.artifacts)} artifacts selected, "
        f"{extracted_count} with extracted text, "
        f"{archive_document.downloaded_bytes} bytes downloaded, "
        f"statuses={status_counts}"
    )

    instance_cfg = SecXbrlInstanceCfg(
        user_agent=user_agent,
        start_date=date(2023, 1, 1),
        end_date=date.today(),
        max_documents=1,
        max_artifacts=25,
        max_manifest_entries=5_000,
        max_artifact_bytes=30_000_000,
        max_total_artifact_bytes=150_000_000,
        max_archive_entries=2_000,
        max_archive_uncompressed_bytes=150_000_000,
        max_instance_documents=100,
        min_request_interval_seconds=0.12,
    )
    instance_result = await collect_sec_xbrl_instances("AAPL", cfg=instance_cfg)
    if not instance_result.documents:
        raise AssertionError(
            "AAPL returned no native XBRL instance XML documents"
        )
    instance_document_count = 0
    instance_fact_count = 0
    instance_context_count = 0
    instance_unit_count = 0
    instance_tuple_count = 0
    instance_footnote_count = 0
    instance_calculation_checks = 0
    instance_calculation_statuses: dict[str, int] = {}
    for instance_document in instance_result.documents:
        if not instance_document.source.sha256:
            raise AssertionError("Native XBRL instance source hash is missing")
        data = instance_document.data
        instance_document_count += 1
        instance_fact_count += len(data.facts)
        instance_context_count += len(data.contexts)
        instance_unit_count += len(data.units)
        instance_tuple_count += len(data.tuples)
        instance_footnote_count += len(data.footnotes)
        calculation_analysis = check_instance_calculations(taxonomy_data, data)
        for network in calculation_analysis.networks:
            for check in network.checks:
                instance_calculation_checks += 1
                instance_calculation_statuses[check.status] = (
                    instance_calculation_statuses.get(check.status, 0) + 1
                )
    if (
        instance_fact_count == 0
        or instance_context_count == 0
        or instance_unit_count == 0
    ):
        raise AssertionError(
            "Native XBRL instance extraction returned no facts, contexts "
            "or units"
        )
    print(
        "PASS: native XBRL instances: "
        f"{instance_document_count} documents, "
        f"{instance_fact_count} facts, "
        f"{instance_context_count} contexts, "
        f"{instance_unit_count} units, "
        f"{instance_tuple_count} tuples, "
        f"{instance_footnote_count} footnotes; "
        f"{instance_calculation_checks} calculation checks, "
        f"statuses={instance_calculation_statuses}"
    )

    return 0


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
