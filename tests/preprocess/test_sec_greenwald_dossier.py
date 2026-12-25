from dataclasses import replace
from datetime import date
from decimal import Decimal

import pytest

from quantmind.preprocess.sec_edgar import (
    SecFact,
    SecFiling,
    SecFilingArchive,
    SecFilingArchiveArtifact,
    SecFilingDocument,
    SecIssuer,
    SecSource,
)
from quantmind.preprocess.sec_evidence_coverage import (
    SecEvidenceArtifactFingerprint,
    SecEvidenceCoverageReport,
)
from quantmind.preprocess.sec_filing_tables import (
    SecFilingFootnoteEvidence,
    SecFilingTableEvidence,
    SecFilingTableIndex,
)
from quantmind.preprocess.sec_filing_narratives import (
    SecFilingNarrativeIndex,
    SecFilingNarrativeSection,
)
from quantmind.preprocess.sec_financial_statement_notes import SecDatasetRow
from quantmind.preprocess.sec_greenwald_dossier import (
    index_sec_greenwald_dossier,
)
from quantmind.preprocess.sec_ownership_datasets import (
    SecForm13FCollection,
    SecForm13FDataset,
    SecInsiderTransactionsCollection,
    SecInsiderTransactionsDataset,
    SecOwnershipTable,
)
from quantmind.preprocess.sec_ownership_search import (
    SecOwnershipCandidateDocument,
    SecOwnershipCandidateDocumentsCollection,
    SecOwnershipSearchCollection,
    SecOwnershipSearchHit,
)
from quantmind.preprocess.sec_unified_financial_evidence import (
    EvidenceSourceKind,
    SecFinancialEvidence,
    SecUnifiedFinancialEvidenceIndex,
)

ISSUER = SecIssuer("0000001234", "Example Corporation")
SOURCE = SecSource(
    "https://data.sec.gov/example",
    "a" * 64,
    "2026-12-20T10:00:00+00:00",
)


def _narrative_index() -> SecFilingNarrativeIndex:
    section = SecFilingNarrativeSection(
        accession_number="0000001234-25-000001",
        issuer_cik=ISSUER.cik,
        issuer_name=ISSUER.name,
        form="DEF 14A",
        filing_date=date(2025, 4, 1),
        report_date=None,
        primary_document="proxy.htm",
        filename="proxy.htm",
        is_primary=True,
        content_type="text/html",
        extraction_status="html_extracted",
        section_order=1,
        section_id="executive-compensation-0001",
        heading="Executive Compensation",
        heading_kind="keyword",
        heading_level=2,
        heading_path=("Executive Compensation",),
        line_start=10,
        line_end=15,
        text="The board reviewed executive compensation and related-party awards.",
        topics=("executive_compensation",),
        matched_terms=("compensation", "related party"),
        source_url=(
            "https://www.sec.gov/Archives/edgar/data/1234/"
            "000000123425000001/proxy.htm"
        ),
        source_sha256="b" * 64,
        source_retrieved_at="2026-12-20T10:00:00+00:00",
    )
    return SecFilingNarrativeIndex(
        issuer_cik=ISSUER.cik,
        issuer_name=ISSUER.name,
        source_document_count=1,
        sections=(section,),
        warnings=(),
    )


def _ownership_search(
    hits: tuple[SecOwnershipSearchHit, ...] = (),
) -> SecOwnershipSearchCollection:
    return SecOwnershipSearchCollection(
        queries=("Example Corporation",),
        pages=(),
        hits=tuple(hits),
        sources=(SOURCE,),
        warnings=(),
    )


def _ownership_hit() -> SecOwnershipSearchHit:
    return SecOwnershipSearchHit(
        accession_number="0000005678-25-000099",
        filer_cik="0000005678",
        filer_ciks=("0000005678", "0000009876"),
        form="SC 13D/A",
        root_form="SC 13D",
        filing_date=date(2025, 5, 1),
        report_date=date(2025, 4, 28),
        filename="sc13da.htm",
        document_type="SC 13D/A",
        document_description="Schedule 13D amendment",
        display_names=("Reporting Person LLC", "Co-Reporting Person"),
        document_url=(
            "https://www.sec.gov/Archives/edgar/data/5678/"
            "000000567825000099/sc13da.htm"
        ),
        query="Example Corporation",
        source=SOURCE,
    )


def _financial_evidence(
    source_kind: EvidenceSourceKind, value: str, source_url: str
) -> SecFinancialEvidence:
    observation = SecFact(
        cik=ISSUER.cik,
        taxonomy="us-gaap",
        tag="Assets",
        label="Assets",
        value=Decimal(value),
        unit="USD",
        start=None,
        end=date(2025, 12, 31),
        accession_number="0000001234-26-000001",
        form="10-K",
        filed=date(2026, 2, 15),
        fiscal_year=2025,
        fiscal_period="FY",
        frame="CY2025",
    )
    return SecFinancialEvidence(
        evidence_id=f"{source_kind}:assets",
        source_kind=source_kind,
        issuer_cik=ISSUER.cik,
        issuer_name=ISSUER.name,
        accession_number="0000001234-26-000001",
        form="10-K",
        filing_date="2026-02-15",
        report_date="2025-12-31",
        fiscal_year=2025,
        fiscal_period="FY",
        source_filename="example.htm",
        taxonomy="us-gaap",
        concept="us-gaap:Assets",
        concept_label="Assets",
        raw_value=value,
        unit="USD",
        period_start=None,
        period_end="2025-12-31",
        period_instant=None,
        context_ref="ctx1",
        unit_ref="USD",
        decimals="-3",
        precision=None,
        dimension_segments=None,
        dimensions=(),
        source=SecSource(source_url, "c" * 64, "2026-12-20T10:00:00+00:00"),
        source_record=observation,
    )


def _financial_index() -> SecUnifiedFinancialEvidenceIndex:
    return SecUnifiedFinancialEvidenceIndex(
        issuer_cik=ISSUER.cik,
        issuer_name=ISSUER.name,
        evidence=(
            _financial_evidence(
                "company_facts", "1000", "https://data.sec.gov/companyfacts"
            ),
            _financial_evidence(
                "inline_xbrl",
                "1100",
                "https://www.sec.gov/Archives/edgar/data/1234/example.htm",
            ),
        ),
        warnings=(),
    )


def test_dossier_keeps_third_party_schedule_13d_hits_as_candidates():
    dossier = index_sec_greenwald_dossier(
        issuer=ISSUER,
        filing_narratives=_narrative_index(),
        ownership_search=_ownership_search((_ownership_hit(),)),
    )

    candidate = dossier.by_type("beneficial_ownership_search_candidate")[0]
    assert candidate.issuer_cik == ISSUER.cik
    assert candidate.filer_cik == "0000005678"
    assert candidate.association_status == "cross_filer_search_candidate"
    assert candidate.filing_document_url == _ownership_hit().document_url
    assert candidate.source_url == SOURCE.url
    assert candidate.source_sha256 == SOURCE.sha256
    assert len(dossier.by_accession("0000005678-25-000099")) == 1

    ownership_coverage = next(
        item for item in dossier.topic_coverage if item.topic == "ownership"
    )
    assert ownership_coverage.status == "candidate_only"
    assert ownership_coverage.evidence_count == 0
    assert ownership_coverage.candidate_count == 1


def test_dossier_searches_narrative_and_preserves_original_source_locator():
    dossier = index_sec_greenwald_dossier(
        issuer=ISSUER,
        filing_narratives=_narrative_index(),
        ownership_search=_ownership_search(),
    )

    results = dossier.search("related party")
    assert len(results) == 1
    assert results[0].evidence_kind == "filing_narrative"
    assert results[0].section_id == "executive-compensation-0001"
    assert results[0].line_start == 10
    assert results[0].filing_document_url.endswith("/proxy.htm")
    assert "executive compensation" in (results[0].raw_text or "").lower()

    coverage = next(
        item
        for item in dossier.topic_coverage
        if item.topic == "management_and_governance"
    )
    assert coverage.status == "evidence_available"


def test_dossier_offers_cross_source_fact_comparisons_without_resolving_them():
    dossier = index_sec_greenwald_dossier(
        issuer=ISSUER,
        financial_evidence=_financial_index(),
    )

    assert dossier.evidence_count == 2
    assert len(dossier.comparison_candidates) == 1
    comparison = dossier.comparison_candidates[0]
    assert comparison.concept == "us-gaap:Assets"
    assert comparison.unit == "USD"
    assert comparison.source_families == ("company_facts", "inline_xbrl")
    assert len(comparison.evidence_ids) == 2
    assert "not a conflict finding" in comparison.interpretation
    assert {item.raw_value for item in dossier.by_topic("asset_value")} == {
        "1000",
        "1100",
    }


def test_empty_ownership_search_is_a_collection_gap_not_a_zero_ownership_finding():
    dossier = index_sec_greenwald_dossier(
        issuer=ISSUER,
        ownership_search=_ownership_search(),
    )

    ownership = next(
        item for item in dossier.topic_coverage if item.topic == "ownership"
    )
    assert ownership.status == "no_indexed_evidence"
    assert "not proof" in ownership.interpretation
    assert any("No 13D/G candidates" in warning for warning in dossier.warnings)


def test_dossier_rejects_blank_issuer_name():
    with pytest.raises(ValueError, match="issuer name must not be blank"):
        index_sec_greenwald_dossier(
            issuer=SecIssuer("0000001234", "  "),
            financial_evidence=_financial_index(),
        )


def test_dossier_rejects_issuer_scoped_inputs_with_different_cik():
    mismatched = SecUnifiedFinancialEvidenceIndex(
        issuer_cik="0000009999",
        issuer_name="Different Corporation",
        evidence=(),
        warnings=(),
    )

    with pytest.raises(ValueError, match="same issuer CIK"):
        index_sec_greenwald_dossier(
            issuer=ISSUER,
            financial_evidence=mismatched,
        )


def test_dossier_rejects_mixed_issuer_financial_records_inside_matching_index():
    index = _financial_index()
    mismatched_record = replace(index.evidence[0], issuer_cik="0000009999")
    mismatched_index = replace(index, evidence=(mismatched_record,))

    with pytest.raises(
        ValueError, match="financial evidence records.*same issuer CIK"
    ):
        index_sec_greenwald_dossier(
            issuer=ISSUER,
            financial_evidence=mismatched_index,
        )


def test_dossier_rejects_mixed_issuer_narrative_record_inside_matching_index():
    index = _narrative_index()
    mismatched_section = replace(index.sections[0], issuer_cik="0000009999")
    mismatched_index = replace(index, sections=(mismatched_section,))

    with pytest.raises(ValueError, match="same issuer CIK"):
        index_sec_greenwald_dossier(
            issuer=ISSUER,
            filing_narratives=mismatched_index,
        )\n\n\ndef _table_index(*, table_cik: str, footnote_cik: str) -> SecFilingTableIndex:
    source_record = _narrative_index().sections[0]
    table = SecFilingTableEvidence(
        table_id="table-1",
        issuer_cik=table_cik,
        issuer_name=ISSUER.name,
        accession_number="0000001234-25-000001",
        form="10-K",
        filing_date="2025-02-15",
        report_date="2024-12-31",
        filename="annual.htm",
        source_format="html",
        table_order=1,
        element_id="table-1",
        source_line_start=10,
        source_line_end=20,
        section_id=None,
        section_line_start=None,
        section_line_end=None,
        caption="Debt",
        summary=None,
        rows=(),
        truncated=False,
        source_url="https://www.sec.gov/Archives/edgar/data/1234/annual.htm",
        source_sha256="b" * 64,
        source_retrieved_at="2026-12-20T10:00:00+00:00",
        source_record=source_record,
    )
    footnote = SecFilingFootnoteEvidence(
        footnote_id="fn-1",
        issuer_cik=footnote_cik,
        issuer_name=ISSUER.name,
        accession_number="0000001234-25-000001",
        form="10-K",
        filing_date="2025-02-15",
        report_date="2024-12-31",
        filename="annual.htm",
        source_format="html",
        text="Debt maturity details.",
        element_id="fn-1",
        source_line_start=21,
        source_line_end=22,
        section_id=None,
        section_line_start=None,
        section_line_end=None,
        source_url="https://www.sec.gov/Archives/edgar/data/1234/annual.htm",
        source_sha256="b" * 64,
        source_retrieved_at="2026-12-20T10:00:00+00:00",
        source_record=source_record,
    )
    return SecFilingTableIndex(
        issuer_cik=ISSUER.cik,
        issuer_name=ISSUER.name,
        tables=(table,),
        footnotes=(footnote,),
        warnings=(),
    )


@pytest.mark.parametrize(
    ("table_cik", "footnote_cik"),
    [("0000009999", ISSUER.cik), (ISSUER.cik, "0000009999")],
)
def test_dossier_rejects_mixed_issuer_table_and_footnote_records(
    table_cik: str, footnote_cik: str
):
    with pytest.raises(ValueError, match="same issuer CIK"):
        index_sec_greenwald_dossier(
            issuer=ISSUER,
            filing_tables=_table_index(
                table_cik=table_cik, footnote_cik=footnote_cik
            ),
        )


def test_insider_and_13f_dataset_association_limits_remain_explicit():
    submission = SecDatasetRow(
        (
            ("accession_number", "0000001234-25-000007"),
            ("issuer_cik", ISSUER.cik),
            ("document_type", "4"),
            ("filing_date", "2025-06-01"),
        )
    )
    owner = SecDatasetRow(
        (
            ("accession_number", "0000001234-25-000007"),
            ("rptowner_cik", "0000005678"),
            ("rptowner_name", "Reporting Person"),
        )
    )
    insider_dataset = SecInsiderTransactionsDataset(
        source=SOURCE,
        issuer=ISSUER,
        accession_count=1,
        tables=(
            SecOwnershipTable("submission", (submission,)),
            SecOwnershipTable("reportingowner", (owner,)),
        ),
        warnings=(),
    )
    insider_collection = SecInsiderTransactionsCollection(
        issuer=ISSUER,
        datasets=(insider_dataset,),
        warnings=(),
    )

    form13f_submission = SecDatasetRow(
        (
            ("accession_number", "0000005678-25-000010"),
            ("cik", "0000005678"),
            ("submissiontype", "13F-HR"),
            ("filing_date", "2025-05-15"),
            ("period_of_report", "2025-03-31"),
        )
    )
    holding = SecDatasetRow(
        (
            ("accession_number", "0000005678-25-000010"),
            ("cusip", "123456789"),
            ("nameOfIssuer", "Example Corporation"),
            ("value", "500"),
        )
    )
    form13f_dataset = SecForm13FDataset(
        source=SOURCE,
        cusips=("123456789",),
        accession_count=1,
        tables=(
            SecOwnershipTable("submission", (form13f_submission,)),
            SecOwnershipTable("infotable", (holding,)),
        ),
        warnings=(),
    )
    form13f_collection = SecForm13FCollection(
        cusips=("123456789",),
        datasets=(form13f_dataset,),
        warnings=(),
    )

    dossier = index_sec_greenwald_dossier(
        issuer=ISSUER,
        insider_transactions=insider_collection,
        form13f=form13f_collection,
    )

    insider_records = dossier.by_type("insider_transaction_dataset_row")
    institutional_records = dossier.by_type("institutional_holding_dataset_row")
    assert len(insider_records) == 2
    assert {item.association_status for item in insider_records} == {
        "issuer_cik_filtered_dataset"
    }
    assert insider_records[1].filer_cik == "0000005678"

    assert len(institutional_records) == 2
    assert {item.association_status for item in institutional_records} == {
        "cusip_filtered_candidate"
    }
    assert {item.filer_cik for item in institutional_records} == {"0000005678"}
    assert any(
        "not verified beneficial ownership" in warning
        for warning in dossier.warnings
    )


def test_downloaded_13d_primary_and_search_hit_exhibit_are_distinct_candidates():
    hit = _ownership_hit()
    filing = SecFiling(
        cik=hit.filer_cik,
        accession_number=hit.accession_number,
        form=hit.form,
        filing_date=hit.filing_date,
        report_date=hit.report_date,
        primary_document="sc13da.htm",
        primary_doc_description=hit.document_description,
    )
    submission_source = SecSource(
        "https://data.sec.gov/submissions/CIK0000005678.json",
        "a" * 64,
        "2026-12-20T10:00:00+00:00",
    )
    primary_source = SecSource(
        hit.document_url.rsplit("/", 1)[0] + "/sc13da.htm",
        "b" * 64,
        "2026-12-20T10:01:00+00:00",
    )
    matched_source = SecSource(
        hit.document_url, "c" * 64, "2026-12-20T10:02:00+00:00"
    )
    extra_source = SecSource(
        hit.document_url.rsplit("/", 1)[0] + "/ex99-2.htm",
        "d" * 64,
        "2026-12-20T10:03:00+00:00",
    )
    primary_document = SecFilingDocument(
        filing=filing,
        content=(
            "Item 2 identifies the reporting person. The reporting person "
            "holds voting power in the subject class."
        ),
        content_type="text/html",
        source=primary_source,
    )
    matched_filing = SecFiling(
        cik=hit.filer_cik,
        accession_number=hit.accession_number,
        form=hit.form,
        filing_date=hit.filing_date,
        report_date=hit.report_date,
        primary_document=hit.filename,
        primary_doc_description=hit.document_description,
    )
    matched_document = SecFilingDocument(
        filing=matched_filing,
        content=(
            "Material Agreement. The reporting person may nominate two "
            "directors and has consent rights."
        ),
        content_type="text/html",
        source=matched_source,
    )
    archive = SecFilingArchive(
        filing=filing,
        manifest_source=SecSource(
            hit.document_url.rsplit("/", 1)[0] + "/index.json",
            "e" * 64,
            "2026-12-20T10:00:00+00:00",
        ),
        listed_file_count=3,
        downloaded_bytes=150,
        artifacts=(
            SecFilingArchiveArtifact(
                filing=filing,
                filename="sc13da.htm",
                declared_size=50,
                content_type="text/html",
                content=primary_document.content,
                extraction_status="html_extracted",
                source=primary_source,
                is_primary=True,
            ),
            SecFilingArchiveArtifact(
                filing=filing,
                filename=hit.filename,
                declared_size=50,
                content_type="text/html",
                content=matched_document.content,
                extraction_status="html_extracted",
                source=matched_source,
                is_primary=False,
            ),
            SecFilingArchiveArtifact(
                filing=filing,
                filename="ex99-2.htm",
                declared_size=50,
                content_type="text/html",
                content="Other ownership agreement attachment.",
                extraction_status="html_extracted",
                source=extra_source,
                is_primary=False,
            ),
        ),
        warnings=(),
    )
    ownership_documents = SecOwnershipCandidateDocumentsCollection(
        issuer=ISSUER,
        documents=(
            SecOwnershipCandidateDocument(
                search_hit=hit,
                filing=filing,
                primary_document=primary_document,
                matched_document=matched_document,
                archive=archive,
                submission_sources=(submission_source,),
                primary_document_resolved=True,
            ),
        ),
        warnings=(),
    )
    dossier = index_sec_greenwald_dossier(
        issuer=ISSUER,
        ownership_documents=ownership_documents,
    )

    primary_records = dossier.by_type("beneficial_ownership_filing_candidate")
    assert len(primary_records) == 1
    primary_record = primary_records[0]
    assert primary_record.source_filename == "sc13da.htm"
    assert primary_record.source_url == primary_source.url
    assert primary_record.source_sha256 == primary_source.sha256
    assert primary_record.filing_document_url == primary_source.url
    assert "voting power" in (primary_record.raw_text or "")
    assert dossier.search("voting power") == (primary_record,)

    matched_records = dossier.by_type(
        "beneficial_ownership_search_hit_document_candidate"
    )
    assert len(matched_records) == 1
    matched_record = matched_records[0]
    assert matched_record.source_filename == hit.filename
    assert matched_record.source_url == matched_source.url
    assert matched_record.source_sha256 == matched_source.sha256
    assert "may be an exhibit" in matched_record.concept
    assert matched_record.association_status == "cross_filer_search_candidate"
    assert dossier.search("consent rights") == (matched_record,)

    attachments = dossier.by_type(
        "beneficial_ownership_filing_artifact_candidate"
    )
    assert len(attachments) == 1
    assert attachments[0].source_filename == "ex99-2.htm"
    assert attachments[0].source_sha256 == extra_source.sha256
    assert attachments[0].association_status == "cross_filer_search_candidate"
    assert dossier.search("Other ownership agreement") == attachments

    ownership = next(
        item for item in dossier.topic_coverage if item.topic == "ownership"
    )
    assert ownership.status == "candidate_only"
    assert ownership.evidence_count == 0
    assert ownership.candidate_count == 3


def test_dossier_compares_coverage_snapshots_without_calling_missing_data_deleted():
    previous = SecEvidenceCoverageReport(
        issuer_cik=ISSUER.cik,
        issuer_name=ISSUER.name,
        requested_forms=("10-K",),
        requested_start_date=None,
        requested_end_date=None,
        observed_forms=("10-K",),
        requested_forms_not_observed=(),
        filing_accessions=("0000001234-25-000001",),
        amendment_accessions=(),
        out_of_scope_accessions=(),
        sources=(),
        artifacts=(
            SecEvidenceArtifactFingerprint(
                source_kind="filing_archive",
                source_key="filing:annual",
                accession_number="0000001234-25-000001",
                filename="annual.htm",
                url="https://sec.example/annual.htm",
                sha256="a" * 64,
                retrieved_at="2026-12-20T10:00:00Z",
            ),
        ),
        warnings=(),
        snapshot_sha256="b" * 64,
    )
    current = SecEvidenceCoverageReport(
        issuer_cik=ISSUER.cik,
        issuer_name=ISSUER.name,
        requested_forms=("10-K",),
        requested_start_date=None,
        requested_end_date=None,
        observed_forms=("10-K",),
        requested_forms_not_observed=(),
        filing_accessions=("0000001234-26-000001",),
        amendment_accessions=(),
        out_of_scope_accessions=(),
        sources=(),
        artifacts=(
            SecEvidenceArtifactFingerprint(
                source_kind="filing_archive",
                source_key="filing:annual",
                accession_number="0000001234-25-000001",
                filename="annual.htm",
                url="https://sec.example/annual.htm",
                sha256="c" * 64,
                retrieved_at="2026-12-25T10:00:00Z",
            ),
        ),
        warnings=(),
        snapshot_sha256="d" * 64,
    )

    dossier = index_sec_greenwald_dossier(
        issuer=ISSUER,
        coverage_report=current,
        previous_coverage_report=previous,
    )

    diff = dossier.coverage_refresh_diff
    assert diff is not None
    assert diff.newly_observed_accessions == ("0000001234-26-000001",)
    assert diff.no_longer_observed_accessions == ("0000001234-25-000001",)
    assert len(diff.changed_artifacts) == 1
    assert diff.changed_artifacts[0].previous_sha256 == "a" * 64
    assert diff.changed_artifacts[0].current_sha256 == "c" * 64
    assert any(
        "must not be interpreted as deleted" in item for item in diff.warnings
    )


def test_dossier_does_not_infer_refresh_changes_without_current_coverage():
    previous = SecEvidenceCoverageReport(
        issuer_cik=ISSUER.cik,
        issuer_name=ISSUER.name,
        requested_forms=("10-K",),
        requested_start_date=None,
        requested_end_date=None,
        observed_forms=(),
        requested_forms_not_observed=("10-K",),
        filing_accessions=(),
        amendment_accessions=(),
        out_of_scope_accessions=(),
        sources=(),
        artifacts=(),
        warnings=(),
        snapshot_sha256="e" * 64,
    )

    dossier = index_sec_greenwald_dossier(
        issuer=ISSUER,
        previous_coverage_report=previous,
    )

    assert dossier.coverage_refresh_diff is None
    assert any(
        "refresh changes are unknown" in item for item in dossier.warnings
    )
