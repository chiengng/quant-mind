"""End-to-end, provenance-preserving SEC collection for Greenwald research.

The flow coordinates the existing SEC collectors and pure indexers. It keeps
all source-specific collections in the returned bundle so the dossier never
replaces the underlying filings, datasets, or extraction warnings.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from quantmind.configs.sec_edgar import (
    SecFilingArchiveCfg,
    SecFinancialsCfg,
    SecFinancialStatementNotesCfg,
    SecForm13FCfg,
    SecInlineXbrlCfg,
    SecInsiderTransactionsCfg,
    SecTaxonomyCfg,
    SecXbrlInstanceCfg,
)
from quantmind.configs.sec_ownership_search import (
    SecBeneficialOwnershipSearchCfg,
)
from quantmind.flows.greenwald_sec_evidence_review import (
    SecGreenwaldEvidenceReview,
    review_sec_unified_evidence_for_greenwald,
)
from quantmind.flows.sec_edgar import (
    collect_sec_filing_archive,
    collect_sec_financial_statement_notes,
    collect_sec_financials,
    collect_sec_form13f_holdings,
    collect_sec_inline_xbrl,
    collect_sec_insider_transactions,
    collect_sec_taxonomy,
    collect_sec_xbrl_instances,
)
from quantmind.flows.sec_ownership_search import (
    collect_sec_beneficial_ownership_documents,
    search_sec_beneficial_ownership,
)
from quantmind.preprocess.sec_capex_intent_narrative import (
    SecCapexIntentNarrativeReview,
    index_sec_capex_intent_narrative_leads,
)
from quantmind.preprocess.sec_capex_reinvestment import (
    SecCapexReinvestmentReview,
    assess_sec_capex_reinvestment,
)
from quantmind.preprocess.sec_capital_structure_risk import (
    SecCapitalStructureRiskIndex,
    index_sec_capital_structure_risk,
)
from quantmind.preprocess.sec_dimensional_facts import (
    inventory_inline_dimensional_facts,
    inventory_native_dimensional_facts,
)
from quantmind.preprocess.sec_dimensional_taxonomy import (
    assess_dimensional_facts_against_taxonomy,
)
from quantmind.preprocess.sec_edgar import (
    SecFilingArchiveCollection,
    SecFinancials,
    SecInlineXbrlCollection,
    SecIssuer,
    SecTaxonomyCollection,
    SecXbrlInstanceCollection,
)
from quantmind.preprocess.sec_evidence_coverage import (
    SecEvidenceCoverageReport,
    index_sec_evidence_coverage,
)
from quantmind.preprocess.sec_fact_version_history import (
    SecFactVersionHistory,
    index_sec_fact_version_history,
)
from quantmind.preprocess.sec_filing_narratives import (
    SecFilingNarrativeIndex,
    index_sec_filing_narratives,
)
from quantmind.preprocess.sec_filing_tables import (
    SecFilingTableIndex,
    index_sec_filing_tables,
)
from quantmind.preprocess.sec_financial_statement_notes import (
    SecFinancialStatementNotesCollection,
)
from quantmind.preprocess.sec_greenwald_dossier import (
    SecGreenwaldDossier,
    index_sec_greenwald_dossier,
)
from quantmind.preprocess.sec_greenwald_margins import (
    build_sec_greenwald_margin_review,
)
from quantmind.preprocess.sec_greenwald_metric_candidates import (
    map_sec_greenwald_metric_candidates,
)
from quantmind.preprocess.sec_greenwald_readiness import (
    SecGreenwaldReadinessReport,
    assess_sec_greenwald_readiness,
)
from quantmind.preprocess.sec_greenwald_review_bundle import (
    SecGreenwaldDimensionalReview,
    SecGreenwaldReviewBundle,
    SecGreenwaldSegmentReview,
    build_sec_greenwald_review_bundle,
)
from quantmind.preprocess.sec_greenwald_segment_disclosures import (
    assess_sec_greenwald_segment_disclosures,
)
from quantmind.preprocess.sec_greenwald_tax_rate import (
    build_sec_greenwald_tax_rate_review,
)
from quantmind.preprocess.sec_narrative_unusual_items import (
    SecNarrativeUnusualItemReview,
    index_sec_narrative_unusual_item_leads,
)
from quantmind.preprocess.sec_ownership_datasets import (
    SecForm13FCollection,
    SecInsiderTransactionsCollection,
)
from quantmind.preprocess.sec_ownership_search import (
    SecOwnershipCandidateDocumentsCollection,
    SecOwnershipSearchCollection,
)
from quantmind.preprocess.sec_research_inputs import (
    SecResearchInputIndex,
    index_sec_financial_statement_notes,
)
from quantmind.preprocess.sec_unified_financial_evidence import (
    SecUnifiedFinancialEvidenceIndex,
    index_sec_financial_evidence,
)
from quantmind.preprocess.sec_unusual_items import (
    SecUnusualItemReview,
    index_sec_unusual_item_leads,
)


@dataclass(frozen=True, slots=True)
class SecGreenwaldSourceScope:
    """Configured and observed bounds for one SEC source family."""

    source_family: str
    forms: tuple[str, ...]
    start_date: date | None
    end_date: date | None
    record_limit: int | None
    records_collected: int
    source_urls: tuple[str, ...]
    auto_discovered: bool = False


@dataclass(frozen=True, slots=True)
class SecGreenwaldResearchBundle:
    """Raw SEC collections, derived indexes, coverage and final dossier."""

    issuer: SecIssuer
    financials: SecFinancials
    financial_statement_notes: SecFinancialStatementNotesCollection
    financial_statement_notes_index: SecResearchInputIndex
    filing_archive: SecFilingArchiveCollection
    inline_xbrl: SecInlineXbrlCollection
    native_xbrl: SecXbrlInstanceCollection
    taxonomy: SecTaxonomyCollection
    financial_evidence: SecUnifiedFinancialEvidenceIndex
    unified_evidence_review: SecGreenwaldEvidenceReview
    filing_narratives: SecFilingNarrativeIndex
    filing_tables: SecFilingTableIndex
    capital_structure_risk: SecCapitalStructureRiskIndex
    fact_version_history: SecFactVersionHistory
    capex_reinvestment: SecCapexReinvestmentReview
    unusual_items: SecUnusualItemReview
    narrative_unusual_items: SecNarrativeUnusualItemReview
    narrative_capex_intent: SecCapexIntentNarrativeReview
    ownership_search: SecOwnershipSearchCollection
    ownership_documents: SecOwnershipCandidateDocumentsCollection
    insider_transactions: SecInsiderTransactionsCollection
    form13f: SecForm13FCollection | None
    source_scopes: tuple[SecGreenwaldSourceScope, ...]
    coverage_report: SecEvidenceCoverageReport
    dossier: SecGreenwaldDossier
    readiness: SecGreenwaldReadinessReport
    review_bundle: SecGreenwaldReviewBundle
    warnings: tuple[str, ...]


def _require_dataset_date_bounds(
    source_name: str,
    *,
    dataset_urls: tuple[str, ...],
    start_date: date | None,
    end_date: date | None,
) -> None:
    """Require explicit bounds before resolving an SEC dataset index page."""
    if not dataset_urls and (start_date is None or end_date is None):
        raise ValueError(
            f"{source_name} requires start_date and end_date when "
            "dataset_urls is empty and SEC archive auto-discovery is enabled"
        )


def _index_dimensional_taxonomy_reviews(
    inline_xbrl: SecInlineXbrlCollection,
    taxonomy: SecTaxonomyCollection,
    native_xbrl: SecXbrlInstanceCollection | None = None,
) -> tuple[
    tuple[SecGreenwaldDimensionalReview, ...],
    tuple[SecGreenwaldSegmentReview, ...],
    tuple[str, ...],
]:
    """Assess Inline and native XBRL filings against their accession taxonomy."""
    taxonomy_by_accession = {
        item.filing.accession_number: item for item in taxonomy.documents
    }
    reviews: list[SecGreenwaldDimensionalReview] = []
    segment_reviews: list[SecGreenwaldSegmentReview] = []
    warnings: list[str] = []
    native_documents = native_xbrl.documents if native_xbrl is not None else ()
    if not inline_xbrl.documents and not native_documents:
        warnings.append(
            "No Inline or native XBRL filing documents were available for "
            "dimensional review. This is not evidence that the issuer has no "
            "dimensional disclosures."
        )
    for inline_document in inline_xbrl.documents:
        taxonomy_document = taxonomy_by_accession.get(
            inline_document.filing.accession_number
        )
        if taxonomy_document is None:
            warnings.append(
                f"No parsed taxonomy DTS matched Inline XBRL accession "
                f"{inline_document.filing.accession_number}; dimensional "
                "membership remains unresolved for this filing."
            )
            continue
        inventory = inventory_inline_dimensional_facts(inline_document.data)
        review = assess_dimensional_facts_against_taxonomy(
            inventory, taxonomy_document.data
        )
        taxonomy_sources = {
            source.url: source
            for source in (
                taxonomy_document.source,
                *taxonomy_document.taxonomy_sources,
            )
        }
        ordered_taxonomy_sources = tuple(
            taxonomy_sources[key] for key in sorted(taxonomy_sources)
        )
        reviews.append(
            SecGreenwaldDimensionalReview(
                filing=inline_document.filing,
                inline_source=inline_document.source,
                taxonomy_sources=ordered_taxonomy_sources,
                review=review,
            )
        )
        segment_review = assess_sec_greenwald_segment_disclosures(
            inventory,
            review,
            units=inline_document.data.units,
            taxonomy_data=taxonomy_document.data,
        )
        segment_reviews.append(
            SecGreenwaldSegmentReview(
                filing=inline_document.filing,
                inline_source=inline_document.source,
                taxonomy_sources=ordered_taxonomy_sources,
                review=segment_review,
            )
        )
        warnings.extend(segment_review.warnings)
        if not inventory.observations:
            warnings.append(
                f"Inline XBRL accession {inline_document.filing.accession_number} "
                "yielded no dimensional fact observations. Check filing and "
                "context coverage; this is not evidence that dimensional "
                "disclosures are absent."
            )

    for native_document in native_documents:
        taxonomy_document = taxonomy_by_accession.get(
            native_document.filing.accession_number
        )
        if taxonomy_document is None:
            warnings.append(
                f"No parsed taxonomy DTS matched native XBRL accession "
                f"{native_document.filing.accession_number}; dimensional "
                "membership remains unresolved for this filing."
            )
            continue
        inventory = inventory_native_dimensional_facts(native_document.data)
        review = assess_dimensional_facts_against_taxonomy(
            inventory, taxonomy_document.data
        )
        taxonomy_sources = {
            source.url: source
            for source in (
                taxonomy_document.source,
                *taxonomy_document.taxonomy_sources,
            )
        }
        ordered_taxonomy_sources = tuple(
            taxonomy_sources[key] for key in sorted(taxonomy_sources)
        )
        reviews.append(
            SecGreenwaldDimensionalReview(
                filing=native_document.filing,
                inline_source=None,
                taxonomy_sources=ordered_taxonomy_sources,
                review=review,
                native_source=native_document.source,
            )
        )
        segment_review = assess_sec_greenwald_segment_disclosures(
            inventory,
            review,
            units=native_document.data.units,
            taxonomy_data=taxonomy_document.data,
        )
        segment_reviews.append(
            SecGreenwaldSegmentReview(
                filing=native_document.filing,
                inline_source=None,
                taxonomy_sources=ordered_taxonomy_sources,
                review=segment_review,
                native_source=native_document.source,
            )
        )
        warnings.extend(segment_review.warnings)
        if not inventory.observations:
            warnings.append(
                f"Native XBRL accession {native_document.filing.accession_number} "
                "yielded no dimensional fact observations. Check filing and "
                "context coverage; this is not evidence that dimensional "
                "disclosures are absent."
            )

    return (
        tuple(reviews),
        tuple(segment_reviews),
        tuple(dict.fromkeys(warnings)),
    )


async def collect_sec_greenwald_research(
    ticker_or_cik: str,
    *,
    financials_cfg: SecFinancialsCfg,
    financial_statement_notes_cfg: SecFinancialStatementNotesCfg,
    filing_archive_cfg: SecFilingArchiveCfg,
    inline_xbrl_cfg: SecInlineXbrlCfg,
    xbrl_instance_cfg: SecXbrlInstanceCfg,
    taxonomy_cfg: SecTaxonomyCfg,
    ownership_search_cfg: SecBeneficialOwnershipSearchCfg,
    insider_transactions_cfg: SecInsiderTransactionsCfg,
    form13f_cfg: SecForm13FCfg | None = None,
    cusips: tuple[str, ...] = (),
    coverage_forms: tuple[str, ...] | None = None,
    coverage_start_date: date | None = None,
    coverage_end_date: date | None = None,
) -> SecGreenwaldResearchBundle:
    """Collect and index SEC evidence used in a Greenwald-style investigation.

    All network collection is sequential to respect the SEC's conservative
    request pacing. Each collector retains its own date/form bounds and source
    hashes. The unified coverage scope is optional; when omitted, it records
    the Company Facts filing forms but leaves the global date bounds open
    because the other SEC source families may use different windows.

    Financial Statement and Notes, insider and optional 13F archives are
    official SEC ZIP data sets. Empty dataset_urls trigger bounded discovery
    from their official SEC index pages and therefore require start/end dates.
    Explicit SEC ZIP URL lists remain supported.
    The 13F source is only collected when both a 13F config and a caller-supplied
    CUSIP crosswalk are supplied; the flow never guesses CUSIPs from a ticker.

    The result includes every raw collection as well as derived indexes. Empty
    or bounded source results remain visible through warnings and the coverage
    report; they are not interpreted as proof that SEC disclosures do not exist.
    """
    token = ticker_or_cik.strip()
    if not token:
        raise ValueError("ticker_or_cik must not be blank")

    configs = (
        financials_cfg,
        financial_statement_notes_cfg,
        filing_archive_cfg,
        inline_xbrl_cfg,
        xbrl_instance_cfg,
        taxonomy_cfg,
        ownership_search_cfg,
        insider_transactions_cfg,
    )
    if form13f_cfg is not None:
        configs = (*configs, form13f_cfg)
    user_agents = {item.user_agent.strip() for item in configs}
    if len(user_agents) != 1:
        raise ValueError(
            "all SEC source configs must use the same SEC contact User-Agent"
        )
    if form13f_cfg is None and cusips:
        raise ValueError(
            "a SecForm13FCfg is required when a CUSIP crosswalk is supplied"
        )
    if form13f_cfg is not None and not cusips:
        raise ValueError(
            "Form 13F collection requires caller-supplied issuer security CUSIPs"
        )
    if (
        coverage_start_date is not None
        and coverage_end_date is not None
        and coverage_start_date > coverage_end_date
    ):
        raise ValueError(
            "coverage_start_date must be on or before coverage_end_date"
        )

    _require_dataset_date_bounds(
        "financial_statement_notes_cfg",
        dataset_urls=financial_statement_notes_cfg.dataset_urls,
        start_date=financial_statement_notes_cfg.start_date,
        end_date=financial_statement_notes_cfg.end_date,
    )
    _require_dataset_date_bounds(
        "insider_transactions_cfg",
        dataset_urls=insider_transactions_cfg.dataset_urls,
        start_date=insider_transactions_cfg.start_date,
        end_date=insider_transactions_cfg.end_date,
    )
    if form13f_cfg is not None:
        _require_dataset_date_bounds(
            "form13f_cfg",
            dataset_urls=form13f_cfg.dataset_urls,
            start_date=form13f_cfg.start_date,
            end_date=form13f_cfg.end_date,
        )

    # Acquisition is intentionally sequential. The SEC clients share a
    # process-wide pacing clock, and large ZIP sources should not be fetched in
    # parallel with issuer filing archives.
    financials = await collect_sec_financials(token, cfg=financials_cfg)
    notes = await collect_sec_financial_statement_notes(
        token, cfg=financial_statement_notes_cfg
    )
    archive = await collect_sec_filing_archive(token, cfg=filing_archive_cfg)
    inline_xbrl = await collect_sec_inline_xbrl(token, cfg=inline_xbrl_cfg)
    native_xbrl = await collect_sec_xbrl_instances(token, cfg=xbrl_instance_cfg)
    taxonomy = await collect_sec_taxonomy(token, cfg=taxonomy_cfg)
    ownership_search = await search_sec_beneficial_ownership(
        token, cfg=ownership_search_cfg
    )
    ownership_documents = await collect_sec_beneficial_ownership_documents(
        financials.issuer,
        ownership_search,
        cfg=ownership_search_cfg,
        archive_cfg=filing_archive_cfg,
    )
    insider_transactions = await collect_sec_insider_transactions(
        token, cfg=insider_transactions_cfg
    )
    form13f = (
        await collect_sec_form13f_holdings(cusips, cfg=form13f_cfg)
        if form13f_cfg is not None
        else None
    )

    notes_index = index_sec_financial_statement_notes(notes)
    financial_evidence = index_sec_financial_evidence(
        company_facts=financials,
        financial_statement_notes=notes_index,
        inline_xbrl=inline_xbrl,
        native_xbrl=native_xbrl,
    )
    filing_narratives = index_sec_filing_narratives(archive)
    filing_tables = index_sec_filing_tables(
        filing_narratives=filing_narratives,
        filing_archive=archive,
    )
    capital_structure_risk = index_sec_capital_structure_risk(
        financial_evidence=financial_evidence,
        filing_narratives=filing_narratives,
    )

    selected_coverage_forms = (
        coverage_forms if coverage_forms is not None else financials_cfg.forms
    )
    coverage_report = index_sec_evidence_coverage(
        financials=financials,
        financial_statement_notes=notes,
        financial_statement_notes_index=notes_index,
        financial_evidence=financial_evidence,
        filing_archive=archive,
        filing_narratives=filing_narratives,
        filing_tables=filing_tables,
        capital_structure_risk=capital_structure_risk,
        ownership_search=ownership_search,
        ownership_documents=ownership_documents,
        insider_transactions=insider_transactions,
        form13f=form13f,
        requested_forms=selected_coverage_forms,
        start_date=coverage_start_date,
        end_date=coverage_end_date,
    )
    dossier = index_sec_greenwald_dossier(
        issuer=financials.issuer,
        financial_evidence=financial_evidence,
        filing_narratives=filing_narratives,
        filing_tables=filing_tables,
        capital_structure_risk=capital_structure_risk,
        ownership_search=ownership_search,
        ownership_documents=ownership_documents,
        insider_transactions=insider_transactions,
        form13f=form13f,
        coverage_report=coverage_report,
    )

    (
        dimensional_reviews,
        segment_reviews,
        dimensional_warnings,
    ) = _index_dimensional_taxonomy_reviews(inline_xbrl, taxonomy, native_xbrl)
    taxonomies_by_accession = {
        item.filing.accession_number: item.data for item in taxonomy.documents
    }
    unified_evidence_review = review_sec_unified_evidence_for_greenwald(
        financial_evidence,
        taxonomies_by_accession=taxonomies_by_accession,
    )
    company_facts_source = next(
        (
            source
            for source in financials.sources
            if "companyfacts" in source.url.casefold()
        ),
        None,
    )
    metric_candidates = map_sec_greenwald_metric_candidates(
        financials.facts,
        taxonomies_by_accession=taxonomies_by_accession,
        company_facts_source=company_facts_source,
    )
    tax_rate_review = build_sec_greenwald_tax_rate_review(metric_candidates)
    margin_review = build_sec_greenwald_margin_review(metric_candidates)
    fact_version_history = index_sec_fact_version_history(financials.facts)
    capex_reinvestment = assess_sec_capex_reinvestment(financials.facts)
    unusual_items = index_sec_unusual_item_leads(
        financials.facts, taxonomies_by_accession=taxonomies_by_accession
    )
    narrative_unusual_items = index_sec_narrative_unusual_item_leads(
        filing_narratives.sections
    )
    narrative_capex_intent = index_sec_capex_intent_narrative_leads(
        filing_narratives.sections
    )
    readiness = assess_sec_greenwald_readiness(
        dossier,
        metric_candidates=metric_candidates,
        unified_metric_candidates=unified_evidence_review.metric_review,
        segment_disclosures=tuple(item.review for item in segment_reviews),
        segment_table_indexes=(filing_tables,),
        asset_claim_table_indexes=(filing_tables,),
        capital_structure_risk=capital_structure_risk,
        fact_version_history=fact_version_history,
        capex_reinvestment=capex_reinvestment,
        unusual_items=unusual_items,
        narrative_unusual_items=narrative_unusual_items,
        narrative_capex_intent=narrative_capex_intent,
    )
    review_bundle = build_sec_greenwald_review_bundle(
        financials.facts,
        expected_cik=financials.issuer.cik,
        capital_structure_risk=capital_structure_risk,
        dimensional_taxonomy=dimensional_reviews,
        metric_candidates=metric_candidates,
        unified_metric_candidates=unified_evidence_review.metric_review,
        margin_review=margin_review,
        segment_disclosures=segment_reviews,
        segment_table_indexes=(filing_tables,),
        asset_claim_table_indexes=(filing_tables,),
        tax_rate_review=tax_rate_review,
        readiness=readiness,
        fact_version_history=fact_version_history,
        capex_reinvestment=capex_reinvestment,
        unusual_items=unusual_items,
        narrative_unusual_items=narrative_unusual_items,
        narrative_capex_intent=narrative_capex_intent,
        taxonomies_by_accession=taxonomies_by_accession,
        narrative_sections=filing_narratives.sections,
    )

    scopes = [
        SecGreenwaldSourceScope(
            source_family="company_facts_and_submissions",
            forms=financials_cfg.forms,
            start_date=financials_cfg.start_date,
            end_date=financials_cfg.end_date,
            record_limit=None,
            records_collected=len(financials.filings),
            source_urls=tuple(source.url for source in financials.sources),
        ),
        SecGreenwaldSourceScope(
            source_family="financial_statement_notes",
            forms=financial_statement_notes_cfg.forms,
            start_date=financial_statement_notes_cfg.start_date,
            end_date=financial_statement_notes_cfg.end_date,
            record_limit=financial_statement_notes_cfg.max_period_archives,
            records_collected=len(notes.datasets),
            source_urls=tuple(source.url for source in notes.sources),
            auto_discovered=not financial_statement_notes_cfg.dataset_urls,
        ),
        SecGreenwaldSourceScope(
            source_family="filing_archive",
            forms=filing_archive_cfg.forms,
            start_date=filing_archive_cfg.start_date,
            end_date=filing_archive_cfg.end_date,
            record_limit=filing_archive_cfg.max_documents,
            records_collected=len(archive.documents),
            source_urls=tuple(source.url for source in archive.sources),
        ),
        SecGreenwaldSourceScope(
            source_family="inline_xbrl",
            forms=inline_xbrl_cfg.forms,
            start_date=inline_xbrl_cfg.start_date,
            end_date=inline_xbrl_cfg.end_date,
            record_limit=inline_xbrl_cfg.max_documents,
            records_collected=len(inline_xbrl.documents),
            source_urls=tuple(source.url for source in inline_xbrl.sources),
        ),
        SecGreenwaldSourceScope(
            source_family="native_xbrl",
            forms=xbrl_instance_cfg.forms,
            start_date=xbrl_instance_cfg.start_date,
            end_date=xbrl_instance_cfg.end_date,
            record_limit=xbrl_instance_cfg.max_documents,
            records_collected=len(native_xbrl.documents),
            source_urls=tuple(source.url for source in native_xbrl.sources),
        ),
        SecGreenwaldSourceScope(
            source_family="taxonomy",
            forms=taxonomy_cfg.forms,
            start_date=taxonomy_cfg.start_date,
            end_date=taxonomy_cfg.end_date,
            record_limit=taxonomy_cfg.max_documents,
            records_collected=len(taxonomy.documents),
            source_urls=tuple(source.url for source in taxonomy.sources),
        ),
        SecGreenwaldSourceScope(
            source_family="beneficial_ownership_search",
            forms=ownership_search_cfg.forms,
            start_date=ownership_search_cfg.start_date,
            end_date=ownership_search_cfg.end_date,
            record_limit=ownership_search_cfg.max_hits,
            records_collected=len(ownership_search.hits),
            source_urls=tuple(
                source.url for source in ownership_search.sources
            ),
        ),
        SecGreenwaldSourceScope(
            source_family="beneficial_ownership_filing_documents",
            forms=ownership_search_cfg.forms,
            start_date=ownership_search_cfg.start_date,
            end_date=ownership_search_cfg.end_date,
            record_limit=ownership_search_cfg.max_candidate_documents,
            records_collected=len(ownership_documents.documents),
            source_urls=tuple(
                source.url for source in ownership_documents.sources
            ),
        ),
        SecGreenwaldSourceScope(
            source_family="insider_transactions",
            forms=insider_transactions_cfg.forms,
            start_date=insider_transactions_cfg.start_date,
            end_date=insider_transactions_cfg.end_date,
            record_limit=insider_transactions_cfg.max_period_archives,
            records_collected=len(insider_transactions.datasets),
            source_urls=tuple(
                source.url for source in insider_transactions.sources
            ),
            auto_discovered=not insider_transactions_cfg.dataset_urls,
        ),
    ]
    if form13f_cfg is not None and form13f is not None:
        scopes.append(
            SecGreenwaldSourceScope(
                source_family="form13f",
                forms=form13f_cfg.forms,
                start_date=form13f_cfg.start_date,
                end_date=form13f_cfg.end_date,
                record_limit=form13f_cfg.max_period_archives,
                records_collected=len(form13f.datasets),
                source_urls=tuple(source.url for source in form13f.sources),
                auto_discovered=not form13f_cfg.dataset_urls,
            )
        )
    warnings: list[str] = []
    for source_warnings in (
        financials.warnings,
        notes.warnings,
        archive.warnings,
        inline_xbrl.warnings,
        native_xbrl.warnings,
        taxonomy.warnings,
        ownership_search.warnings,
        ownership_documents.warnings,
        insider_transactions.warnings,
        *((form13f.warnings,) if form13f is not None else ()),
        coverage_report.warnings,
        dossier.warnings,
        dimensional_warnings,
        unified_evidence_review.warnings,
        review_bundle.warnings,
    ):
        warnings.extend(source_warnings)
    if form13f is None:
        warnings.append(
            "Form 13F data was not collected: provide an issuer CUSIP crosswalk "
            "and SecForm13FCfg to include institutional holdings candidates."
        )

    # The source scopes intentionally remain per-family. A single global date
    # window must be supplied explicitly to the coverage report to avoid
    # misclassifying cross-filer ownership candidates as out of scope.
    return SecGreenwaldResearchBundle(
        issuer=financials.issuer,
        financials=financials,
        financial_statement_notes=notes,
        financial_statement_notes_index=notes_index,
        filing_archive=archive,
        inline_xbrl=inline_xbrl,
        native_xbrl=native_xbrl,
        taxonomy=taxonomy,
        financial_evidence=financial_evidence,
        unified_evidence_review=unified_evidence_review,
        filing_narratives=filing_narratives,
        filing_tables=filing_tables,
        capital_structure_risk=capital_structure_risk,
        fact_version_history=fact_version_history,
        capex_reinvestment=capex_reinvestment,
        unusual_items=unusual_items,
        narrative_unusual_items=narrative_unusual_items,
        narrative_capex_intent=narrative_capex_intent,
        ownership_search=ownership_search,
        ownership_documents=ownership_documents,
        insider_transactions=insider_transactions,
        form13f=form13f,
        source_scopes=tuple(scopes),
        coverage_report=coverage_report,
        dossier=dossier,
        readiness=readiness,
        review_bundle=review_bundle,
        warnings=tuple(dict.fromkeys(warnings)),
    )


__all__ = [
    "SecGreenwaldResearchBundle",
    "SecGreenwaldSourceScope",
    "collect_sec_greenwald_research",
]
