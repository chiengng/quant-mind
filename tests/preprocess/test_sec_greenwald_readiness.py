"""Offline tests for criterion-level Greenwald SEC evidence readiness."""

from dataclasses import replace
from datetime import date
from decimal import Decimal
from types import SimpleNamespace

from quantmind.preprocess.sec_capital_structure_risk import (
    index_sec_capital_structure_risk,
)
from quantmind.preprocess.sec_edgar import SecFact, SecIssuer, SecSource
from quantmind.preprocess.sec_evidence_coverage import (
    CoverageSourceKind,
    SecEvidenceCoverageReport,
    SecEvidenceSourceCoverage,
)
from quantmind.preprocess.sec_fact_version_history import (
    index_sec_fact_version_history,
)
from quantmind.preprocess.sec_filing_narratives import (
    SecFilingNarrativeIndex,
    SecFilingNarrativeSection,
)
from quantmind.preprocess.sec_filing_tables import (
    SecFilingFootnoteEvidence,
    SecFilingTableCell,
    SecFilingTableEvidence,
    SecFilingTableIndex,
    SecFilingTableRow,
)
from quantmind.preprocess.sec_greenwald_dossier import (
    index_sec_greenwald_dossier,
)
from quantmind.preprocess.sec_greenwald_metric_candidates import (
    SecGreenwaldMetricCandidate,
    SecGreenwaldMetricCandidateGroup,
    SecGreenwaldMetricCandidateReview,
    SecGreenwaldMetricDefinition,
)
from quantmind.preprocess.sec_greenwald_metric_candidates_unified import (
    SecUnifiedGreenwaldMetricCandidate,
    SecUnifiedGreenwaldMetricCandidateReview,
    SecUnifiedGreenwaldMetricDiscoveryCandidate,
)
from quantmind.preprocess.sec_greenwald_readiness import (
    assess_sec_greenwald_readiness,
)
from quantmind.preprocess.sec_greenwald_segment_disclosures import (
    SecGreenwaldSegmentDisclosureReview,
)
from quantmind.preprocess.sec_ownership_search import (
    SecOwnershipSearchCollection,
    SecOwnershipSearchHit,
)
from quantmind.preprocess.sec_unified_financial_evidence import (
    SecFinancialEvidence,
    SecUnifiedFinancialEvidenceIndex,
)

ISSUER = SecIssuer("0000001234", "Example Corporation")
SOURCE = SecSource(
    "https://data.sec.gov/companyfacts",
    "a" * 64,
    "2026-12-20T10:00:00+00:00",
)


def _financial_index(
    with_fact: bool = True,
) -> SecUnifiedFinancialEvidenceIndex:
    evidence = ()
    if with_fact:
        fact = SecFact(
            cik=ISSUER.cik,
            taxonomy="us-gaap",
            tag="Assets",
            label="Assets",
            value=Decimal("1000"),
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
        evidence = (
            SecFinancialEvidence(
                evidence_id="company_facts:assets",
                source_kind="company_facts",
                issuer_cik=ISSUER.cik,
                issuer_name=ISSUER.name,
                accession_number="0000001234-26-000001",
                form="10-K",
                filing_date="2026-02-15",
                report_date="2025-12-31",
                fiscal_year=2025,
                fiscal_period="FY",
                source_filename="companyfacts.json",
                taxonomy="us-gaap",
                concept="us-gaap:Assets",
                concept_label="Assets",
                raw_value="1000",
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
                source=SOURCE,
                source_record=fact,
            ),
        )
    return SecUnifiedFinancialEvidenceIndex(
        issuer_cik=ISSUER.cik,
        issuer_name=ISSUER.name,
        evidence=evidence,
        warnings=(),
    )


def _source_coverage(
    kind: CoverageSourceKind,
    *,
    available: bool = True,
    record_count: int = 1,
    warnings: tuple[str, ...] = (),
) -> SecEvidenceSourceCoverage:
    return SecEvidenceSourceCoverage(
        source_kind=kind,
        available=available,
        record_count=record_count,
        filing_count=1 if record_count else 0,
        unique_accession_count=1 if record_count else 0,
        accession_numbers=("0000001234-26-000001",) if record_count else (),
        forms=("10-K",) if record_count else (),
        amendment_filing_count=0,
        first_filing_date="2026-02-15" if record_count else None,
        last_filing_date="2026-02-15" if record_count else None,
        first_report_period="2025-12-31" if record_count else None,
        last_report_period="2025-12-31" if record_count else None,
        source_artifact_count=1 if record_count else 0,
        missing_source_provenance_count=0,
        warnings=warnings,
    )


def _coverage(
    sources: tuple[SecEvidenceSourceCoverage, ...],
) -> SecEvidenceCoverageReport:
    return SecEvidenceCoverageReport(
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
        sources=sources,
        artifacts=(),
        warnings=(),
        snapshot_sha256="b" * 64,
    )


def _asset_sources(
    *,
    record_count: int = 1,
    notes_warnings: tuple[str, ...] = (),
) -> tuple[SecEvidenceSourceCoverage, ...]:
    return (
        _source_coverage("company_facts", record_count=record_count),
        _source_coverage(
            "financial_statement_notes_archives",
            record_count=record_count,
            warnings=notes_warnings,
        ),
        _source_coverage("filing_archive", record_count=record_count),
    )


def test_asset_value_readiness_requires_evidence_and_core_sources():
    dossier = index_sec_greenwald_dossier(
        issuer=ISSUER,
        financial_evidence=_financial_index(),
        coverage_report=_coverage(_asset_sources()),
    )

    result = assess_sec_greenwald_readiness(dossier).by_criterion("asset_value")

    assert result.status == "evidence_available"
    assert result.evidence_count == 1
    assert result.candidate_count == 0
    assert all(item.status == "available" for item in result.required_sources)


def test_readiness_reports_automated_metric_and_segment_input_coverage():
    dossier = index_sec_greenwald_dossier(
        issuer=ISSUER,
        financial_evidence=_financial_index(),
        coverage_report=_coverage(_asset_sources()),
    )
    source_fact = SecFact(
        cik=ISSUER.cik,
        taxonomy="us-gaap",
        tag="Revenues",
        label="Revenue",
        value=Decimal("100"),
        unit="USD",
        start=date(2025, 1, 1),
        end=date(2025, 12, 31),
        accession_number="0000001234-26-000001",
        form="10-K",
        filed=date(2026, 2, 15),
        fiscal_year=2025,
        fiscal_period="FY",
        frame="CY2025",
    )
    definition = SecGreenwaldMetricDefinition(
        metric="revenue",
        taxonomy="us-gaap",
        tag="Revenues",
        period_type="duration",
        description="Revenue.",
        mapping_source="test mapping",
    )
    mapped = SecGreenwaldMetricCandidate(
        fact=source_fact,
        metric="revenue",
        status="mapped",
        mapping=definition,
        taxonomy_concept_qnames=(),
        taxonomy_source_urls=(),
        company_facts_source=SOURCE,
        warnings=(),
    )
    provisional = SecGreenwaldMetricCandidate(
        fact=source_fact,
        metric="revenue",
        status="taxonomy_not_supplied",
        mapping=definition,
        taxonomy_concept_qnames=(),
        taxonomy_source_urls=(),
        company_facts_source=SOURCE,
        warnings=("provisional mapping",),
    )
    unmapped = SecGreenwaldMetricCandidate(
        fact=source_fact,
        metric=None,
        status="unmapped",
        mapping=None,
        taxonomy_concept_qnames=(),
        taxonomy_source_urls=(),
        company_facts_source=SOURCE,
        warnings=("unmapped tag",),
    )
    conflict_group = SecGreenwaldMetricCandidateGroup(
        cik=ISSUER.cik,
        metric="revenue",
        unit="USD",
        period_start=date(2025, 1, 1),
        period_end=date(2025, 12, 31),
        candidate_indices=(0, 1),
        tags=("Revenues",),
        accessions=("0000001234-26-000001",),
        missing_accession_count=0,
        status="repeated_same_tag_same_accession",
        distinct_values=("100", "125"),
        same_tag_accession_value_conflict=True,
    )
    metric_review = SecGreenwaldMetricCandidateReview(
        candidates=(mapped, provisional, unmapped),
        unmapped_facts=(source_fact,),
        warnings=(),
        groups=(conflict_group,),
    )
    segment_review = SecGreenwaldSegmentDisclosureReview(
        candidates=(),
        observation_count=2,
        dimension_count=2,
        warnings=(),
    )

    table_index = SecFilingTableIndex(
        issuer_cik=ISSUER.cik,
        issuer_name=ISSUER.name,
        tables=(),
        footnotes=(),
        warnings=(),
    )
    report = assess_sec_greenwald_readiness(
        dossier,
        metric_candidates=metric_review,
        segment_disclosures=(segment_review,),
        segment_table_indexes=(table_index,),
        asset_claim_table_indexes=(table_index,),
    )

    automated = report.automated_inputs
    assert automated is not None
    assert automated.metric_candidate_count == 3
    assert automated.mapped_metric_candidate_count == 1
    assert automated.provisional_metric_candidate_count == 1
    assert automated.unmapped_metric_candidate_count == 1
    assert automated.metric_group_count == 1
    assert automated.same_accession_metric_conflict_group_count == 1
    assert automated.segment_candidate_count == 0
    assert automated.segment_filing_count == 1
    assert automated.segment_table_index_count == 1
    assert automated.segment_table_count == 0
    assert automated.segment_table_candidate_count == 0
    assert automated.segment_table_value_candidate_count == 0
    assert automated.segment_table_footnote_count == 0
    assert automated.segment_table_unresolved_footnote_reference_count == 0
    assert automated.segment_table_linked_footnote_reference_count == 0
    assert automated.asset_claim_table_index_count == 1
    assert automated.asset_claim_table_count == 0
    assert automated.asset_claim_table_candidate_count == 0
    assert automated.asset_claim_table_value_candidate_count == 0
    assert automated.asset_claim_table_footnote_count == 0
    assert automated.asset_claim_table_unresolved_footnote_reference_count == 0
    assert automated.asset_claim_table_linked_footnote_reference_count == 0
    assert any("unknown" in item for item in automated.warnings)


def test_automated_readiness_counts_working_capital_and_owner_earnings_leads():
    dossier = index_sec_greenwald_dossier(
        issuer=ISSUER,
        financial_evidence=_financial_index(),
        coverage_report=_coverage(_asset_sources()),
    )
    source_fact = SecFact(
        cik=ISSUER.cik,
        taxonomy="us-gaap",
        tag="Revenues",
        label="Revenue",
        value=Decimal("100"),
        unit="USD",
        start=date(2025, 1, 1),
        end=date(2025, 12, 31),
        accession_number="0000001234-26-000001",
        form="10-K",
        filed=date(2026, 2, 15),
        fiscal_year=2025,
        fiscal_period="FY",
        frame="CY2025",
    )
    definition = SecGreenwaldMetricDefinition(
        metric="revenue",
        taxonomy="us-gaap",
        tag="Revenues",
        period_type="duration",
        description="Review candidate.",
        mapping_source="test mapping",
    )
    base = SecGreenwaldMetricCandidate(
        fact=source_fact,
        metric="revenue",
        status="mapped",
        mapping=definition,
        taxonomy_concept_qnames=(),
        taxonomy_source_urls=(),
        company_facts_source=SOURCE,
        warnings=(),
    )
    working_capital = replace(base, metric="accounts_receivable")
    owner_earnings = replace(base, metric="operating_income")
    review = SecGreenwaldMetricCandidateReview(
        candidates=(base, working_capital, owner_earnings),
        unmapped_facts=(),
        warnings=(),
    )

    report = assess_sec_greenwald_readiness(dossier, metric_candidates=review)

    assert report.automated_inputs is not None
    assert report.automated_inputs.working_capital_candidate_count == 1
    assert report.automated_inputs.owner_earnings_candidate_count == 1


def test_readiness_surfaces_truncated_source_as_limited():
    dossier = index_sec_greenwald_dossier(
        issuer=ISSUER,
        financial_evidence=_financial_index(),
        coverage_report=_coverage(
            _asset_sources(notes_warnings=("NUM table row limit reached.",))
        ),
    )

    result = assess_sec_greenwald_readiness(dossier).by_criterion("asset_value")

    assert result.status == "limited"
    notes = next(
        item
        for item in result.required_sources
        if item.source_kind == "financial_statement_notes_archives"
    )
    assert notes.status == "limited"
    assert "row limit" in notes.warnings[0]


def test_empty_supplied_sources_are_not_treated_as_evidence_of_absence():
    dossier = index_sec_greenwald_dossier(
        issuer=ISSUER,
        financial_evidence=_financial_index(with_fact=False),
        coverage_report=_coverage(_asset_sources(record_count=0)),
    )

    result = assess_sec_greenwald_readiness(dossier).by_criterion("asset_value")

    assert result.status == "no_indexed_evidence"
    assert result.evidence_count == 0
    assert any(
        "not interpret this as evidence of absence" in item
        for item in result.limitations
    )


def test_missing_coverage_report_is_explicitly_unavailable():
    dossier = index_sec_greenwald_dossier(
        issuer=ISSUER,
        financial_evidence=_financial_index(with_fact=False),
    )

    report = assess_sec_greenwald_readiness(dossier)

    assert report.coverage_snapshot_sha256 is None
    assert report.by_criterion("asset_value").status == "coverage_unavailable"
    assert any(
        "No SecEvidenceCoverageReport" in item for item in report.warnings
    )
    assert report.automated_inputs is not None
    assert any(
        "metric review was not supplied" in item
        for item in report.automated_inputs.warnings
    )
    assert any(
        "segment/business-mix review was not supplied" in item.casefold()
        for item in report.automated_inputs.warnings
    )


def test_cross_filer_ownership_candidate_is_not_issuer_linked_evidence():
    hit = SecOwnershipSearchHit(
        accession_number="0000005678-25-000099",
        filer_cik="0000005678",
        filer_ciks=("0000005678",),
        form="SC 13D",
        root_form="SC 13D",
        filing_date=date(2025, 5, 1),
        report_date=date(2025, 4, 28),
        filename="sc13d.htm",
        document_type="SC 13D",
        document_description="Schedule 13D",
        display_names=("Reporting Person LLC",),
        document_url="https://www.sec.gov/Archives/edgar/data/5678/example.htm",
        query="Example Corporation",
        source=SOURCE,
    )
    search = SecOwnershipSearchCollection(
        queries=("Example Corporation",),
        pages=(),
        hits=(hit,),
        sources=(SOURCE,),
        warnings=(),
    )
    dossier = index_sec_greenwald_dossier(
        issuer=ISSUER,
        ownership_search=search,
    )

    result = assess_sec_greenwald_readiness(dossier).by_criterion(
        "management_and_governance"
    )

    assert result.status == "candidate_only"
    assert result.evidence_count == 0
    assert result.candidate_count == 1


def test_readiness_counts_accession_scoped_table_footnotes_and_links():
    source = SecFilingNarrativeSection(
        accession_number="0000001234-26-000001",
        issuer_cik=ISSUER.cik,
        issuer_name=ISSUER.name,
        form="10-K",
        filing_date=date(2026, 2, 15),
        report_date=date(2025, 12, 31),
        primary_document="annual-report.htm",
        filename="annual-report.htm",
        is_primary=True,
        content_type="text/html",
        extraction_status="html_extracted",
        section_order=1,
        section_id="notes",
        heading="Notes",
        heading_kind="sec_item",
        heading_level=1,
        heading_path=("Notes",),
        line_start=8,
        line_end=40,
        text="",
        topics=(),
        matched_terms=(),
        source_url="https://sec.example/filing.htm",
        source_sha256="a" * 64,
        source_retrieved_at="2026-12-24T12:00:00+00:00",
    )
    header = SecFilingTableRow(
        0,
        (
            SecFilingTableCell(0, 0, "header", "Maturity", None, 12, (), False),
            SecFilingTableCell(
                0,
                1,
                "header",
                "Amount USD millions FY 2025",
                None,
                12,
                (),
                False,
            ),
        ),
        True,
        12,
    )
    data = SecFilingTableRow(
        1,
        (
            SecFilingTableCell(
                1, 0, "data", "Operating lease liabilities", None, 13, (), False
            ),
            SecFilingTableCell(
                1, 1, "data", "123", None, 13, ("fn1", "fn2"), False
            ),
        ),
        False,
        13,
    )
    table = SecFilingTableEvidence(
        table_id="0000001234-26-000001:annual-report.htm:table-1",
        issuer_cik=ISSUER.cik,
        issuer_name=ISSUER.name,
        accession_number="0000001234-26-000001",
        form="10-K",
        filing_date="2026-02-15",
        report_date="2025-12-31",
        filename="annual-report.htm",
        source_format="html",
        table_order=1,
        element_id="lease-table",
        source_line_start=10,
        source_line_end=30,
        section_id="notes",
        section_line_start=8,
        section_line_end=40,
        caption="Operating lease liabilities by operating segment",
        summary=None,
        rows=(header, data),
        truncated=False,
        source_url="https://sec.example/filing.htm",
        source_sha256="a" * 64,
        source_retrieved_at="2026-12-24T12:00:00+00:00",
        source_record=source,
    )
    footnote = SecFilingFootnoteEvidence(
        footnote_id="fn1",
        issuer_cik=ISSUER.cik,
        issuer_name=ISSUER.name,
        accession_number=table.accession_number,
        form="10-K",
        filing_date="2026-02-15",
        report_date="2025-12-31",
        filename="annual-report.htm",
        source_format="html",
        text="Variable lease payments are excluded.",
        element_id="fn1",
        source_line_start=31,
        source_line_end=31,
        section_id="notes",
        section_line_start=8,
        section_line_end=40,
        source_url="https://sec.example/filing.htm",
        source_sha256="a" * 64,
        source_retrieved_at="2026-12-24T12:00:00+00:00",
        source_record=source,
    )
    index = SecFilingTableIndex(
        ISSUER.cik, ISSUER.name, (table,), (footnote,), ()
    )
    report = assess_sec_greenwald_readiness(
        index_sec_greenwald_dossier(
            issuer=ISSUER,
            financial_evidence=_financial_index(),
            coverage_report=_coverage(_asset_sources()),
        ),
        segment_table_indexes=(index,),
        asset_claim_table_indexes=(index,),
    )

    automated = report.automated_inputs
    assert automated is not None
    assert automated.segment_table_footnote_count == 1
    assert automated.segment_table_linked_footnote_reference_count == 1
    assert automated.segment_table_unresolved_footnote_reference_count == 1
    assert automated.asset_claim_table_footnote_count == 1
    assert automated.asset_claim_table_linked_footnote_reference_count == 1
    assert automated.asset_claim_table_unresolved_footnote_reference_count == 1


def test_readiness_counts_segment_and_asset_claim_table_dimensions():
    source = SecFilingNarrativeSection(
        accession_number="0000001234-26-000001",
        issuer_cik=ISSUER.cik,
        issuer_name=ISSUER.name,
        form="10-K",
        filing_date=date(2026, 2, 15),
        report_date=date(2025, 12, 31),
        primary_document="annual-report.htm",
        filename="annual-report.htm",
        is_primary=True,
        content_type="text/html",
        extraction_status="html_extracted",
        section_order=1,
        section_id="notes",
        heading="Notes",
        heading_kind="sec_item",
        heading_level=1,
        heading_path=("Notes",),
        line_start=8,
        line_end=40,
        text="",
        topics=(),
        matched_terms=(),
        source_url="https://sec.example/filing.htm",
        source_sha256="a" * 64,
        source_retrieved_at="2026-12-24T12:00:00+00:00",
    )
    table = SecFilingTableEvidence(
        table_id="0000001234-26-000001:annual-report.htm:table-1",
        issuer_cik=ISSUER.cik,
        issuer_name=ISSUER.name,
        accession_number="0000001234-26-000001",
        form="10-K",
        filing_date="2026-02-15",
        report_date="2025-12-31",
        filename="annual-report.htm",
        source_format="html",
        table_order=1,
        element_id="lease-table",
        source_line_start=10,
        source_line_end=30,
        section_id="notes",
        section_line_start=8,
        section_line_end=40,
        caption="Operating lease liabilities by operating segment",
        summary=None,
        rows=(
            SecFilingTableRow(
                0,
                (
                    SecFilingTableCell(
                        0, 0, "header", "Type", None, 12, (), False
                    ),
                    SecFilingTableCell(
                        0,
                        1,
                        "header",
                        "Amount USD millions FY 2025",
                        None,
                        12,
                        (),
                        False,
                    ),
                ),
                True,
                12,
            ),
            SecFilingTableRow(
                1,
                (
                    SecFilingTableCell(
                        1,
                        0,
                        "data",
                        "Operating lease liabilities",
                        None,
                        13,
                        (),
                        False,
                    ),
                    SecFilingTableCell(
                        1, 1, "data", "123", None, 13, (), False
                    ),
                ),
                False,
                13,
            ),
        ),
        truncated=False,
        source_url="https://sec.example/filing.htm",
        source_sha256="a" * 64,
        source_retrieved_at="2026-12-24T12:00:00+00:00",
        source_record=source,
    )
    index = SecFilingTableIndex(ISSUER.cik, ISSUER.name, (table,), (), ())
    report = assess_sec_greenwald_readiness(
        index_sec_greenwald_dossier(
            issuer=ISSUER,
            financial_evidence=_financial_index(),
            coverage_report=_coverage(_asset_sources()),
        ),
        segment_table_indexes=(index,),
        asset_claim_table_indexes=(index,),
    )

    automated = report.automated_inputs
    assert automated is not None
    assert automated.segment_table_dimension_counts == (
        ("business_segment", 1),
    )
    assert automated.asset_claim_table_dimension_counts == (
        ("lease_commitments", 1),
    )


def test_readiness_counts_capital_structure_risk_leads_by_category():
    section = SecFilingNarrativeSection(
        accession_number="0000001234-26-000001",
        issuer_cik=ISSUER.cik,
        issuer_name=ISSUER.name,
        form="10-K",
        filing_date=date(2026, 2, 15),
        report_date=date(2025, 12, 31),
        primary_document="annual-report.htm",
        filename="annual-report.htm",
        is_primary=True,
        content_type="text/html",
        extraction_status="html_extracted",
        section_order=1,
        section_id="debt-notes",
        heading="Debt maturities and covenants",
        heading_kind="sec_item",
        heading_level=1,
        heading_path=("Notes", "Debt maturities and covenants"),
        line_start=20,
        line_end=35,
        text=(
            "The company has scheduled debt maturities and a revolving "
            "credit facility subject to leverage covenants."
        ),
        topics=("debt_and_liquidity",),
        matched_terms=(
            "debt maturities",
            "revolving credit",
            "leverage covenants",
        ),
        source_url="https://sec.example/filing.htm",
        source_sha256="b" * 64,
        source_retrieved_at="2026-12-24T12:00:00+00:00",
    )
    narratives = SecFilingNarrativeIndex(
        ISSUER.cik, ISSUER.name, 1, (section,), ()
    )
    risk_index = index_sec_capital_structure_risk(filing_narratives=narratives)
    report = assess_sec_greenwald_readiness(
        index_sec_greenwald_dossier(
            issuer=ISSUER,
            financial_evidence=_financial_index(),
            coverage_report=_coverage(_asset_sources()),
        ),
        capital_structure_risk=risk_index,
    )

    automated = report.automated_inputs
    assert automated is not None
    assert automated.capital_structure_risk_lead_count == risk_index.lead_count
    counts = dict(automated.capital_structure_risk_category_counts)
    assert counts["debt_maturities"] >= 1
    assert counts["covenants_and_restrictions"] >= 1


def test_missing_capital_structure_risk_index_remains_unknown():
    report = assess_sec_greenwald_readiness(
        index_sec_greenwald_dossier(
            issuer=ISSUER,
            financial_evidence=_financial_index(),
            coverage_report=_coverage(_asset_sources()),
        )
    )
    automated = report.automated_inputs
    assert automated is not None
    assert automated.capital_structure_risk_lead_count == 0
    assert automated.capital_structure_risk_category_counts == ()
    assert any(
        "category-level coverage is unknown" in warning
        for warning in automated.warnings
    )


def test_readiness_reports_amendment_and_fact_version_conflicts():
    dossier = index_sec_greenwald_dossier(
        issuer=ISSUER,
        financial_evidence=_financial_index(),
        coverage_report=_coverage(_asset_sources()),
    )
    original = SecFact(
        cik=ISSUER.cik,
        taxonomy="us-gaap",
        tag="Revenues",
        label="Revenue",
        value=Decimal("100"),
        unit="USD",
        start=date(2025, 1, 1),
        end=date(2025, 12, 31),
        accession_number="0000001234-26-000001",
        form="10-K",
        filed=date(2026, 2, 15),
        fiscal_year=2025,
        fiscal_period="FY",
        frame="CY2025",
    )
    amended = replace(
        original,
        value=Decimal("110"),
        accession_number="0000001234-26-000009",
        form="10-K/A",
        filed=date(2026, 3, 1),
    )
    amended_duplicate = replace(amended, value=Decimal("115"))
    history = index_sec_fact_version_history(
        (original, amended, amended_duplicate)
    )

    report = assess_sec_greenwald_readiness(
        dossier,
        fact_version_history=history,
    )

    automated = report.automated_inputs
    assert automated is not None
    assert automated.fact_version_count == 3
    assert automated.amended_fact_version_count == 2
    assert automated.fact_revision_candidate_count == 1
    assert automated.same_accession_fact_conflict_count == 1
    assert any(
        "no filing version is preferred" in item for item in automated.warnings
    )
    assert any(
        "competing observations remain unresolved" in item
        for item in automated.warnings
    )


def test_missing_fact_version_history_is_reported_as_unknown():
    report = assess_sec_greenwald_readiness(
        index_sec_greenwald_dossier(
            issuer=ISSUER,
            financial_evidence=_financial_index(),
            coverage_report=_coverage(_asset_sources()),
        )
    )

    automated = report.automated_inputs
    assert automated is not None
    assert automated.fact_version_count == 0
    assert automated.amended_fact_version_count == 0
    assert automated.fact_revision_candidate_count == 0
    assert automated.same_accession_fact_conflict_count == 0
    assert any(
        "amendment and revision-conflict coverage is unknown" in item
        for item in automated.warnings
    )


def test_readiness_counts_capex_and_unusual_item_review_leads():
    report = assess_sec_greenwald_readiness(
        index_sec_greenwald_dossier(
            issuer=ISSUER,
            financial_evidence=_financial_index(),
            coverage_report=_coverage(_asset_sources()),
        ),
        capex_reinvestment=SimpleNamespace(
            candidates=(object(), object()), warnings=("capex review warning",)
        ),
        unusual_items=SimpleNamespace(
            leads=(object(),), warnings=("fact lead warning",)
        ),
        narrative_unusual_items=SimpleNamespace(
            leads=(object(), object()), section_count=7, warnings=()
        ),
        narrative_capex_intent=SimpleNamespace(
            leads=(object(),), section_count=5, warnings=()
        ),
    )

    automated = report.automated_inputs
    assert automated is not None
    assert automated.capex_reinvestment_candidate_count == 2
    assert automated.unusual_item_fact_lead_count == 1
    assert automated.narrative_unusual_item_lead_count == 2
    assert automated.narrative_unusual_item_section_count == 7
    assert automated.narrative_capex_intent_lead_count == 1
    assert automated.narrative_capex_intent_section_count == 5
    assert "capex review warning" in automated.warnings
    assert "fact lead warning" in automated.warnings


def test_missing_capex_and_unusual_item_reviews_remain_unknown():
    report = assess_sec_greenwald_readiness(
        index_sec_greenwald_dossier(
            issuer=ISSUER,
            financial_evidence=_financial_index(),
            coverage_report=_coverage(_asset_sources()),
        )
    )

    automated = report.automated_inputs
    assert automated is not None
    assert automated.capex_reinvestment_candidate_count == 0
    assert automated.unusual_item_fact_lead_count == 0
    assert automated.narrative_unusual_item_lead_count == 0
    assert automated.narrative_capex_intent_lead_count == 0
    assert any(
        "candidate coverage is unknown" in item for item in automated.warnings
    )
    assert any(
        "fact-lead coverage is unknown" in item for item in automated.warnings
    )
    assert any(
        "lead and section coverage is unknown" in item
        for item in automated.warnings
    )



def test_readiness_counts_unified_metric_mapping_and_discovery_separately():
    dossier = index_sec_greenwald_dossier(
        issuer=ISSUER,
        financial_evidence=_financial_index(),
        coverage_report=_coverage(_asset_sources()),
    )
    evidence = _financial_index().evidence[0]
    definition = SecGreenwaldMetricDefinition(
        metric="total_assets",
        taxonomy="us-gaap",
        tag="Assets",
        period_type="instant",
        description="Assets.",
        mapping_source="test mapping",
    )
    mapped = SecUnifiedGreenwaldMetricCandidate(
        evidence=evidence,
        metric="total_assets",
        status="mapped",
        mapping=definition,
        taxonomy_concept_qnames=("{http://fasb.org/us-gaap/2025}Assets",),
        taxonomy_source_urls=("https://example.test/us-gaap.xsd",),
        warnings=(),
    )
    provisional = replace(mapped, status="taxonomy_not_supplied")
    unmapped = replace(mapped, metric=None, status="unmapped", mapping=None)
    discovery = SecUnifiedGreenwaldMetricDiscoveryCandidate(
        evidence=evidence,
        proposed_metric="revenue",
        taxonomy_concept_qname="{https://issuer.example/taxonomy}AdjustedRevenue",
        taxonomy_label="Total revenue",
        taxonomy_label_source_url="https://example.test/issuer-labels.xml",
        period_type="duration",
        warning="Discovery only; manual validation required.",
    )
    review = SecUnifiedGreenwaldMetricCandidateReview(
        candidates=(mapped, provisional, unmapped),
        warnings=(),
        discovery_candidates=(discovery,),
    )

    report = assess_sec_greenwald_readiness(
        dossier,
        unified_metric_candidates=review,
    )

    automated = report.automated_inputs
    assert automated is not None
    assert automated.unified_metric_candidate_count == 3
    assert automated.unified_mapped_metric_candidate_count == 1
    assert automated.unified_provisional_metric_candidate_count == 1
    assert automated.unified_unmapped_metric_candidate_count == 1
    assert automated.unified_taxonomy_discovery_candidate_count == 1
    assert any(
        "not counted as mapped metric inputs" in warning
        for warning in automated.warnings
    )
