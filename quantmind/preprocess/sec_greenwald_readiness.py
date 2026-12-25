"""Assess SEC evidence readiness for criterion-level Greenwald research.

This module is a pure diagnostic layer over an assembled dossier and its
coverage report. It does not acquire SEC data, infer that missing evidence is
absent, normalize accounting values, or decide whether a business passes a
Greenwald criterion.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

from quantmind.preprocess.sec_capex_intent_narrative import (
    SecCapexIntentNarrativeReview,
)
from quantmind.preprocess.sec_capex_reinvestment import (
    SecCapexReinvestmentReview,
)
from quantmind.preprocess.sec_capital_structure_risk import (
    SecCapitalStructureRiskIndex,
)
from quantmind.preprocess.sec_evidence_coverage import (
    CoverageSourceKind,
    SecEvidenceCoverageReport,
    SecEvidenceSourceCoverage,
)
from quantmind.preprocess.sec_fact_version_history import (
    SecFactVersionHistory,
)
from quantmind.preprocess.sec_filing_tables import SecFilingTableIndex
from quantmind.preprocess.sec_greenwald_asset_claim_table_values import (
    extract_sec_greenwald_asset_claim_table_values,
)
from quantmind.preprocess.sec_greenwald_asset_claim_tables import (
    discover_sec_greenwald_asset_claim_tables,
)
from quantmind.preprocess.sec_greenwald_dossier import (
    GreenwaldResearchTopic,
    SecGreenwaldDossier,
    SecGreenwaldEvidenceRecord,
)
from quantmind.preprocess.sec_greenwald_metric_candidates import (
    SecGreenwaldMetricCandidateReview,
)
from quantmind.preprocess.sec_greenwald_metric_candidates_unified import (
    SecUnifiedGreenwaldMetricCandidateReview,
)
from quantmind.preprocess.sec_greenwald_segment_disclosures import (
    SecGreenwaldSegmentDisclosureReview,
)
from quantmind.preprocess.sec_greenwald_segment_table_values import (
    extract_sec_greenwald_segment_table_values,
)
from quantmind.preprocess.sec_greenwald_segment_tables import (
    discover_sec_greenwald_segment_tables,
)
from quantmind.preprocess.sec_narrative_unusual_items import (
    SecNarrativeUnusualItemReview,
)
from quantmind.preprocess.sec_unusual_items import SecUnusualItemReview

GreenwaldCriterion = Literal[
    "asset_value",
    "liabilities_and_claims",
    "earnings_power",
    "maintenance_and_reinvestment",
    "franchise_quality",
    "management_and_governance",
    "growth",
]
SourceReadinessStatus = Literal[
    "available",
    "not_supplied",
    "no_records",
    "limited",
    "warning",
    "coverage_unavailable",
]
CriterionReadinessStatus = Literal[
    "evidence_available",
    "partial",
    "limited",
    "candidate_only",
    "no_indexed_evidence",
    "not_supplied",
    "coverage_unavailable",
]


@dataclass(frozen=True, slots=True)
class SecGreenwaldSourceReadiness:
    """Coverage state for one source family required by a criterion."""

    source_kind: CoverageSourceKind
    status: SourceReadinessStatus
    record_count: int
    filing_count: int
    warnings: tuple[str, ...]
    interpretation: str


@dataclass(frozen=True, slots=True)
class SecGreenwaldCriterionReadiness:
    """Evidence readiness for one Greenwald research criterion."""

    criterion: GreenwaldCriterion
    topics: tuple[GreenwaldResearchTopic, ...]
    status: CriterionReadinessStatus
    evidence_count: int
    candidate_count: int
    required_sources: tuple[SecGreenwaldSourceReadiness, ...]
    supporting_sources: tuple[SecGreenwaldSourceReadiness, ...]
    limitations: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class SecGreenwaldAutomatedInputReadiness:
    """Coverage counts for machine-generated metric, segment and asset/claims leads."""

    metric_candidate_count: int
    mapped_metric_candidate_count: int
    provisional_metric_candidate_count: int
    unmapped_metric_candidate_count: int
    unified_metric_candidate_count: int
    unified_mapped_metric_candidate_count: int
    unified_provisional_metric_candidate_count: int
    unified_unmapped_metric_candidate_count: int
    unified_taxonomy_discovery_candidate_count: int
    fact_version_count: int
    amended_fact_version_count: int
    fact_revision_candidate_count: int
    same_accession_fact_conflict_count: int
    metric_group_count: int
    same_accession_metric_conflict_group_count: int
    segment_candidate_count: int
    segment_filing_count: int
    segment_table_index_count: int
    segment_table_count: int
    segment_table_candidate_count: int
    segment_table_dimension_counts: tuple[tuple[str, int], ...]
    segment_table_value_candidate_count: int
    segment_table_footnote_count: int
    segment_table_linked_footnote_reference_count: int
    segment_table_unresolved_footnote_reference_count: int
    working_capital_candidate_count: int
    owner_earnings_candidate_count: int
    asset_claim_table_index_count: int
    asset_claim_table_count: int
    asset_claim_table_candidate_count: int
    asset_claim_table_dimension_counts: tuple[tuple[str, int], ...]
    asset_claim_table_value_candidate_count: int
    asset_claim_table_footnote_count: int
    asset_claim_table_linked_footnote_reference_count: int
    asset_claim_table_unresolved_footnote_reference_count: int
    capital_structure_risk_lead_count: int
    capital_structure_risk_category_counts: tuple[tuple[str, int], ...]
    capex_reinvestment_candidate_count: int
    unusual_item_fact_lead_count: int
    narrative_unusual_item_lead_count: int
    narrative_unusual_item_section_count: int
    narrative_capex_intent_lead_count: int
    narrative_capex_intent_section_count: int
    warnings: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class SecGreenwaldReadinessReport:
    """Auditable readiness diagnostics; never a Greenwald investment rating."""

    issuer_cik: str
    issuer_name: str
    criteria: tuple[SecGreenwaldCriterionReadiness, ...]
    coverage_snapshot_sha256: str | None
    warnings: tuple[str, ...]
    automated_inputs: SecGreenwaldAutomatedInputReadiness | None = None

    def by_criterion(
        self, criterion: GreenwaldCriterion
    ) -> SecGreenwaldCriterionReadiness:
        """Return one criterion by its exact Greenwald assessment name."""
        return next(
            item for item in self.criteria if item.criterion == criterion
        )


_CRITERION_SCOPE: dict[
    GreenwaldCriterion,
    tuple[
        tuple[GreenwaldResearchTopic, ...],
        tuple[CoverageSourceKind, ...],
        tuple[CoverageSourceKind, ...],
        str,
    ],
] = {
    "asset_value": (
        ("asset_value",),
        (
            "company_facts",
            "financial_statement_notes_archives",
            "filing_archive",
        ),
        ("filing_tables", "filing_narratives"),
        "Book values are evidence inputs, not liquidation or replacement values.",
    ),
    "liabilities_and_claims": (
        ("liabilities_and_claims", "financial_risk"),
        (
            "company_facts",
            "financial_statement_notes_archives",
            "filing_archive",
        ),
        ("capital_structure_risk", "filing_tables", "filing_narratives"),
        "Legal completeness, priority and settlement values require review.",
    ),
    "earnings_power": (
        ("earnings_power",),
        (
            "company_facts",
            "financial_statement_notes_archives",
            "filing_archive",
        ),
        ("inline_xbrl", "native_xbrl", "filing_tables", "filing_narratives"),
        "Historical reported earnings do not establish sustainable earnings.",
    ),
    "maintenance_and_reinvestment": (
        ("maintenance_and_reinvestment",),
        (
            "company_facts",
            "financial_statement_notes_archives",
            "filing_narratives",
        ),
        ("filing_archive", "filing_tables"),
        "SEC capex disclosure may not distinguish maintenance from growth.",
    ),
    "franchise_quality": (
        ("franchise_quality", "industry_structure", "business_understanding"),
        ("filing_narratives", "filing_tables", "company_facts"),
        ("filing_archive",),
        "Market share, retention, pricing power and durability need corroboration.",
    ),
    "management_and_governance": (
        ("management_and_governance", "ownership"),
        ("filing_narratives", "filing_tables", "insider_transactions"),
        (
            "filing_archive",
            "beneficial_ownership_search",
            "beneficial_ownership_filing_documents",
        ),
        "Ownership search hits remain candidates until the filing is verified.",
    ),
    "growth": (
        ("growth",),
        (
            "company_facts",
            "financial_statement_notes_archives",
            "filing_narratives",
        ),
        ("filing_archive", "filing_tables"),
        "Historical growth and management plans do not prove future returns.",
    ),
}

_LIMIT_MARKERS = (
    "truncat",
    "limit reached",
    "skipped",
    "download_failed",
    "extraction_failed",
    "missing primary",
    "missing content",
    "artifact byte limit",
    "row limit",
    "file limit",
    "total byte limit",
)
_WARNING_MARKERS = (
    "warning",
    "failed",
    "error",
    "missing",
    "unable",
    "could not",
    "not extracted",
)


def _source_readiness(
    source_kind: CoverageSourceKind,
    report: SecEvidenceCoverageReport | None,
) -> SecGreenwaldSourceReadiness:
    if report is None:
        return SecGreenwaldSourceReadiness(
            source_kind=source_kind,
            status="coverage_unavailable",
            record_count=0,
            filing_count=0,
            warnings=(),
            interpretation=(
                "No coverage report was supplied; source scope and collection "
                "completeness cannot be assessed."
            ),
        )

    source: SecEvidenceSourceCoverage | None = report.by_source_kind(
        source_kind
    )
    if source is None or not source.available:
        return SecGreenwaldSourceReadiness(
            source_kind=source_kind,
            status="not_supplied",
            record_count=0 if source is None else source.record_count,
            filing_count=0 if source is None else source.filing_count,
            warnings=() if source is None else source.warnings,
            interpretation=(
                "This source family was not supplied to the coverage report. "
                "That does not establish that the SEC contains no such evidence."
            ),
        )

    warning_text = " ".join(source.warnings).casefold()
    if any(marker in warning_text for marker in _LIMIT_MARKERS):
        status: SourceReadinessStatus = "limited"
        interpretation = (
            "The source was supplied, but a configured limit or extraction "
            "problem may have constrained the indexed evidence."
        )
    elif source.record_count == 0:
        status = "no_records"
        interpretation = (
            "The source was supplied but returned no indexed records; this is "
            "not evidence that the underlying disclosure does not exist."
        )
    elif any(marker in warning_text for marker in _WARNING_MARKERS):
        status = "warning"
        interpretation = (
            "The source was supplied with warnings that require review."
        )
    else:
        status = "available"
        interpretation = (
            "The source was supplied and has indexed records; this does not "
            "prove complete EDGAR coverage."
        )

    return SecGreenwaldSourceReadiness(
        source_kind=source_kind,
        status=status,
        record_count=source.record_count,
        filing_count=source.filing_count,
        warnings=source.warnings,
        interpretation=interpretation,
    )


def _criterion_records(
    dossier: SecGreenwaldDossier,
    topics: tuple[GreenwaldResearchTopic, ...],
) -> tuple[SecGreenwaldEvidenceRecord, ...]:
    selected = set(topics)
    return tuple(
        item for item in dossier.records if selected.intersection(item.topics)
    )


def _criterion_status(
    *,
    evidence_count: int,
    candidate_count: int,
    required: tuple[SecGreenwaldSourceReadiness, ...],
) -> CriterionReadinessStatus:
    if evidence_count == 0 and candidate_count:
        return "candidate_only"
    if evidence_count:
        if any(item.status == "limited" for item in required):
            return "limited"
        if any(
            item.status
            in {"not_supplied", "no_records", "warning", "coverage_unavailable"}
            for item in required
        ):
            return "partial"
        return "evidence_available"
    if all(item.status == "coverage_unavailable" for item in required):
        return "coverage_unavailable"
    if all(item.status == "not_supplied" for item in required):
        return "not_supplied"
    return "no_indexed_evidence"


def _automated_input_readiness(
    metric_candidates: SecGreenwaldMetricCandidateReview | None,
    unified_metric_candidates: SecUnifiedGreenwaldMetricCandidateReview | None,
    segment_disclosures: tuple[SecGreenwaldSegmentDisclosureReview, ...] | None,
    segment_table_indexes: tuple[SecFilingTableIndex, ...] | None,
    asset_claim_table_indexes: tuple[SecFilingTableIndex, ...] | None,
    capital_structure_risk: SecCapitalStructureRiskIndex | None,
    fact_version_history: SecFactVersionHistory | None,
    capex_reinvestment: SecCapexReinvestmentReview | None,
    unusual_items: SecUnusualItemReview | None,
    narrative_unusual_items: SecNarrativeUnusualItemReview | None,
    narrative_capex_intent: SecCapexIntentNarrativeReview | None,
) -> SecGreenwaldAutomatedInputReadiness:
    warnings: list[str] = []
    if fact_version_history is None:
        fact_version_count = 0
        amended_fact_version_count = 0
        fact_revision_candidate_count = 0
        same_accession_fact_conflict_count = 0
        warnings.append(
            "Accession-scoped fact version history was not supplied; "
            "amendment and revision-conflict coverage is unknown."
        )
    else:
        fact_version_count = len(fact_version_history.versions)
        amended_fact_version_count = sum(
            item.is_amendment for item in fact_version_history.versions
        )
        fact_revision_candidate_count = len(
            fact_version_history.revision_candidates
        )
        same_accession_fact_conflict_count = len(
            fact_version_history.same_accession_conflicts
        )
        warnings.extend(fact_version_history.warnings)
        if fact_revision_candidate_count:
            warnings.append(
                "Accession-scoped fact revisions were detected; no filing "
                "version is preferred or selected."
            )
        if same_accession_fact_conflict_count:
            warnings.append(
                "Same-accession fact value conflicts were detected; the "
                "competing observations remain unresolved."
            )
    if metric_candidates is None:
        metric_candidate_count = 0
        mapped_metric_candidate_count = 0
        provisional_metric_candidate_count = 0
        unmapped_metric_candidate_count = 0
        metric_group_count = 0
        same_accession_metric_conflict_group_count = 0
        working_capital_candidate_count = 0
        owner_earnings_candidate_count = 0
        warnings.append(
            "Taxonomy-to-Greenwald metric review was not supplied; automated "
            "metric input coverage is unknown."
        )
    else:
        metric_candidate_count = len(metric_candidates.candidates)
        mapped_metric_candidate_count = sum(
            item.status == "mapped" for item in metric_candidates.candidates
        )
        provisional_metric_candidate_count = sum(
            item.metric is not None and item.status != "mapped"
            for item in metric_candidates.candidates
        )
        unmapped_metric_candidate_count = sum(
            item.status == "unmapped" for item in metric_candidates.candidates
        )
        metric_group_count = len(metric_candidates.groups)
        same_accession_metric_conflict_group_count = sum(
            item.same_tag_accession_value_conflict
            for item in metric_candidates.groups
        )
        working_capital_metrics = {
            "accounts_receivable",
            "inventory",
            "other_current_assets",
            "accounts_payable",
            "accrued_liabilities_current",
        }
        owner_earnings_metrics = {
            "operating_income",
            "income_tax_expense",
            "depreciation_amortization",
            "capital_expenditures",
            "operating_cash_flow",
        }
        working_capital_candidate_count = sum(
            item.metric in working_capital_metrics
            for item in metric_candidates.candidates
        )
        owner_earnings_candidate_count = sum(
            item.metric in owner_earnings_metrics
            for item in metric_candidates.candidates
        )
        warnings.extend(metric_candidates.warnings)

    if unified_metric_candidates is None:
        unified_metric_candidate_count = 0
        unified_mapped_metric_candidate_count = 0
        unified_provisional_metric_candidate_count = 0
        unified_unmapped_metric_candidate_count = 0
        unified_taxonomy_discovery_candidate_count = 0
        warnings.append(
            "Unified SEC metric review was not supplied; cross-source metric "
            "discovery coverage is unknown."
        )
    else:
        unified_candidates = unified_metric_candidates.candidates
        unified_metric_candidate_count = len(unified_candidates)
        unified_mapped_metric_candidate_count = sum(
            item.status == "mapped" for item in unified_candidates
        )
        unified_provisional_metric_candidate_count = sum(
            item.metric is not None and item.status != "mapped"
            for item in unified_candidates
        )
        unified_unmapped_metric_candidate_count = sum(
            item.status == "unmapped" for item in unified_candidates
        )
        unified_taxonomy_discovery_candidate_count = len(
            unified_metric_candidates.discovery_candidates
        )
        warnings.extend(unified_metric_candidates.warnings)
        if unified_taxonomy_discovery_candidate_count:
            warnings.append(
                "Taxonomy-label discovery leads are unverified research "
                "candidates and are not counted as mapped metric inputs."
            )

    if segment_disclosures is None:
        segment_candidate_count = 0
        segment_filing_count = 0
        warnings.append(
            "Segment/business-mix review was not supplied; automated segment "
            "input coverage is unknown."
        )
    else:
        segment_filing_count = len(segment_disclosures)
        segment_candidate_count = sum(
            len(item.candidates) for item in segment_disclosures
        )
        for item in segment_disclosures:
            warnings.extend(item.warnings)
        if not segment_disclosures:
            warnings.append(
                "No filing-level segment reviews were supplied; segment "
                "disclosure coverage is unknown, not absent."
            )

    if segment_table_indexes is None:
        segment_table_index_count = 0
        segment_table_count = 0
        segment_table_candidate_count = 0
        segment_table_dimension_counts: tuple[tuple[str, int], ...] = ()
        segment_table_value_candidate_count = 0
        segment_table_footnote_count = 0
        segment_table_linked_footnote_reference_count = 0
        segment_table_unresolved_footnote_reference_count = 0
        warnings.append(
            "Segment table indexes were not supplied; table and cell-level "
            "business-mix coverage is unknown."
        )
    else:
        segment_table_index_count = len(segment_table_indexes)
        table_reviews = tuple(
            discover_sec_greenwald_segment_tables(index)
            for index in segment_table_indexes
        )
        value_reviews = tuple(
            extract_sec_greenwald_segment_table_values(item)
            for item in table_reviews
        )
        segment_table_count = sum(item.table_count for item in table_reviews)
        segment_table_candidate_count = sum(
            len(item.candidates) for item in table_reviews
        )
        segment_dimensions: dict[str, int] = {}
        for review in table_reviews:
            for candidate in review.candidates:
                for dimension in candidate.dimensions:
                    segment_dimensions[dimension] = (
                        segment_dimensions.get(dimension, 0) + 1
                    )
        segment_table_dimension_counts = tuple(
            sorted(segment_dimensions.items())
        )
        segment_table_value_candidate_count = sum(
            len(item.candidates) for item in value_reviews
        )
        segment_table_footnote_count = sum(
            len(item.footnotes) for item in table_reviews
        )
        segment_table_linked_footnote_reference_count = sum(
            len(candidate.referenced_footnotes)
            for review in value_reviews
            for candidate in review.candidates
        )
        segment_table_unresolved_footnote_reference_count = sum(
            len(candidate.unresolved_footnote_references)
            for review in value_reviews
            for candidate in review.candidates
        )
        for item in (*table_reviews, *value_reviews):
            warnings.extend(item.warnings)
        if not segment_table_indexes:
            warnings.append(
                "No filing table indexes were supplied; table-level coverage "
                "is unknown, not evidence of absence."
            )

    if asset_claim_table_indexes is None:
        asset_claim_table_index_count = 0
        asset_claim_table_count = 0
        asset_claim_table_candidate_count = 0
        asset_claim_table_dimension_counts: tuple[tuple[str, int], ...] = ()
        asset_claim_table_value_candidate_count = 0
        asset_claim_table_footnote_count = 0
        asset_claim_table_linked_footnote_reference_count = 0
        asset_claim_table_unresolved_footnote_reference_count = 0
        warnings.append(
            "Asset/claims table indexes were not supplied; table coverage is unknown."
        )
    else:
        asset_claim_table_index_count = len(asset_claim_table_indexes)
        asset_claim_reviews = tuple(
            discover_sec_greenwald_asset_claim_tables(index)
            for index in asset_claim_table_indexes
        )
        asset_claim_table_count = sum(
            item.table_count for item in asset_claim_reviews
        )
        asset_claim_table_candidate_count = sum(
            len(item.candidates) for item in asset_claim_reviews
        )
        asset_dimensions: dict[str, int] = {}
        for review in asset_claim_reviews:
            for candidate in review.candidates:
                for dimension in candidate.dimensions:
                    asset_dimensions[dimension] = (
                        asset_dimensions.get(dimension, 0) + 1
                    )
        asset_claim_table_dimension_counts = tuple(
            sorted(asset_dimensions.items())
        )
        asset_claim_value_reviews = tuple(
            extract_sec_greenwald_asset_claim_table_values(item)
            for item in asset_claim_reviews
        )
        asset_claim_table_value_candidate_count = sum(
            len(item.candidates) for item in asset_claim_value_reviews
        )
        asset_claim_table_footnote_count = sum(
            len(item.footnotes) for item in asset_claim_reviews
        )
        asset_claim_table_linked_footnote_reference_count = sum(
            len(candidate.referenced_footnotes)
            for review in asset_claim_value_reviews
            for candidate in review.candidates
        )
        asset_claim_table_unresolved_footnote_reference_count = sum(
            len(candidate.unresolved_footnote_references)
            for review in asset_claim_value_reviews
            for candidate in review.candidates
        )
        for item in (*asset_claim_reviews, *asset_claim_value_reviews):
            warnings.extend(item.warnings)

    if capital_structure_risk is None:
        capital_structure_risk_lead_count = 0
        capital_structure_risk_category_counts: tuple[tuple[str, int], ...] = ()
        warnings.append(
            "Capital-structure and risk evidence index was not supplied; "
            "category-level coverage is unknown."
        )
    else:
        capital_structure_risk_lead_count = capital_structure_risk.lead_count
        capital_structure_risk_category_counts = tuple(
            (str(category), count)
            for category, count in capital_structure_risk.category_counts
        )
        warnings.extend(capital_structure_risk.warnings)

    if capex_reinvestment is None:
        capex_reinvestment_candidate_count = 0
        warnings.append(
            "Capex/depreciation comparison review was not supplied; "
            "candidate coverage is unknown."
        )
    else:
        capex_reinvestment_candidate_count = len(capex_reinvestment.candidates)
        warnings.extend(capex_reinvestment.warnings)

    if unusual_items is None:
        unusual_item_fact_lead_count = 0
        warnings.append(
            "Structured unusual-item review was not supplied; fact-lead "
            "coverage is unknown."
        )
    else:
        unusual_item_fact_lead_count = len(unusual_items.leads)
        warnings.extend(unusual_items.warnings)

    if narrative_unusual_items is None:
        narrative_unusual_item_lead_count = 0
        narrative_unusual_item_section_count = 0
        warnings.append(
            "Narrative unusual-item review was not supplied; lead and section "
            "coverage is unknown."
        )
    else:
        narrative_unusual_item_lead_count = len(narrative_unusual_items.leads)
        narrative_unusual_item_section_count = (
            narrative_unusual_items.section_count
        )
        warnings.extend(narrative_unusual_items.warnings)

    if narrative_capex_intent is None:
        narrative_capex_intent_lead_count = 0
        narrative_capex_intent_section_count = 0
        warnings.append(
            "Narrative capex-intent review was not supplied; lead and section "
            "coverage is unknown."
        )
    else:
        narrative_capex_intent_lead_count = len(narrative_capex_intent.leads)
        narrative_capex_intent_section_count = (
            narrative_capex_intent.section_count
        )
        warnings.extend(narrative_capex_intent.warnings)

    return SecGreenwaldAutomatedInputReadiness(
        fact_version_count=fact_version_count,
        amended_fact_version_count=amended_fact_version_count,
        fact_revision_candidate_count=fact_revision_candidate_count,
        same_accession_fact_conflict_count=same_accession_fact_conflict_count,
        metric_candidate_count=metric_candidate_count,
        mapped_metric_candidate_count=mapped_metric_candidate_count,
        provisional_metric_candidate_count=provisional_metric_candidate_count,
        unmapped_metric_candidate_count=unmapped_metric_candidate_count,
        unified_metric_candidate_count=unified_metric_candidate_count,
        unified_mapped_metric_candidate_count=(
            unified_mapped_metric_candidate_count
        ),
        unified_provisional_metric_candidate_count=(
            unified_provisional_metric_candidate_count
        ),
        unified_unmapped_metric_candidate_count=(
            unified_unmapped_metric_candidate_count
        ),
        unified_taxonomy_discovery_candidate_count=(
            unified_taxonomy_discovery_candidate_count
        ),
        metric_group_count=metric_group_count,
        same_accession_metric_conflict_group_count=(
            same_accession_metric_conflict_group_count
        ),
        segment_candidate_count=segment_candidate_count,
        segment_filing_count=segment_filing_count,
        segment_table_index_count=segment_table_index_count,
        segment_table_count=segment_table_count,
        segment_table_candidate_count=segment_table_candidate_count,
        segment_table_dimension_counts=segment_table_dimension_counts,
        segment_table_value_candidate_count=segment_table_value_candidate_count,
        segment_table_footnote_count=segment_table_footnote_count,
        segment_table_linked_footnote_reference_count=(
            segment_table_linked_footnote_reference_count
        ),
        segment_table_unresolved_footnote_reference_count=(
            segment_table_unresolved_footnote_reference_count
        ),
        working_capital_candidate_count=working_capital_candidate_count,
        owner_earnings_candidate_count=owner_earnings_candidate_count,
        asset_claim_table_index_count=asset_claim_table_index_count,
        asset_claim_table_count=asset_claim_table_count,
        asset_claim_table_candidate_count=asset_claim_table_candidate_count,
        asset_claim_table_dimension_counts=asset_claim_table_dimension_counts,
        asset_claim_table_value_candidate_count=asset_claim_table_value_candidate_count,
        asset_claim_table_footnote_count=asset_claim_table_footnote_count,
        asset_claim_table_linked_footnote_reference_count=(
            asset_claim_table_linked_footnote_reference_count
        ),
        asset_claim_table_unresolved_footnote_reference_count=(
            asset_claim_table_unresolved_footnote_reference_count
        ),
        capital_structure_risk_lead_count=capital_structure_risk_lead_count,
        capital_structure_risk_category_counts=(
            capital_structure_risk_category_counts
        ),
        capex_reinvestment_candidate_count=capex_reinvestment_candidate_count,
        unusual_item_fact_lead_count=unusual_item_fact_lead_count,
        narrative_unusual_item_lead_count=narrative_unusual_item_lead_count,
        narrative_unusual_item_section_count=narrative_unusual_item_section_count,
        narrative_capex_intent_lead_count=narrative_capex_intent_lead_count,
        narrative_capex_intent_section_count=narrative_capex_intent_section_count,
        warnings=tuple(dict.fromkeys(warnings)),
    )


def assess_sec_greenwald_readiness(
    dossier: SecGreenwaldDossier,
    *,
    metric_candidates: SecGreenwaldMetricCandidateReview | None = None,
    unified_metric_candidates: SecUnifiedGreenwaldMetricCandidateReview
    | None = None,
    segment_disclosures: tuple[SecGreenwaldSegmentDisclosureReview, ...]
    | None = None,
    segment_table_indexes: tuple[SecFilingTableIndex, ...] | None = None,
    asset_claim_table_indexes: tuple[SecFilingTableIndex, ...] | None = None,
    capital_structure_risk: SecCapitalStructureRiskIndex | None = None,
    fact_version_history: SecFactVersionHistory | None = None,
    capex_reinvestment: SecCapexReinvestmentReview | None = None,
    unusual_items: SecUnusualItemReview | None = None,
    narrative_unusual_items: SecNarrativeUnusualItemReview | None = None,
    narrative_capex_intent: SecCapexIntentNarrativeReview | None = None,
) -> SecGreenwaldReadinessReport:
    """Assess criterion coverage from an existing SEC dossier.

    The report distinguishes issuer-linked evidence from cross-filer/CUSIP
    candidates, missing source families, empty result sets and known extraction
    limits. Optional Company Facts and unified SEC metric reviews, segment
    reviews and other automated leads add machine-generated input coverage
    counts without inflating dossier evidence counts. It is
    intentionally conservative: evidence availability is a research starting
    point, never an assertion that the criterion is met.
    """
    coverage = dossier.coverage_report
    source_kinds: set[CoverageSourceKind] = set()
    for _, required, supporting, _ in _CRITERION_SCOPE.values():
        source_kinds.update(required)
        source_kinds.update(supporting)
    source_states = {
        kind: _source_readiness(kind, coverage) for kind in sorted(source_kinds)
    }

    criteria: list[SecGreenwaldCriterionReadiness] = []
    for criterion, (
        topics,
        required_kinds,
        supporting_kinds,
        limitation,
    ) in _CRITERION_SCOPE.items():
        records = _criterion_records(dossier, topics)
        candidate_records = tuple(
            item
            for item in records
            if item.association_status
            in {"cross_filer_search_candidate", "cusip_filtered_candidate"}
        )
        evidence_records = tuple(
            item for item in records if item not in candidate_records
        )
        required = tuple(source_states[kind] for kind in required_kinds)
        supporting = tuple(source_states[kind] for kind in supporting_kinds)
        status = _criterion_status(
            evidence_count=len(evidence_records),
            candidate_count=len(candidate_records),
            required=required,
        )
        limitations = [limitation]
        if candidate_records:
            limitations.append(
                "Candidate associations are not counted as issuer-linked "
                "evidence and require original-filing verification."
            )
        if any(item.status == "limited" for item in (*required, *supporting)):
            limitations.append(
                "One or more relevant SEC source families report configured "
                "limits or extraction failures."
            )
        if any(item.status == "not_supplied" for item in required):
            limitations.append(
                "One or more required source families were not supplied; "
                "the criterion's SEC evidence coverage is incomplete."
            )
        if status in {"not_supplied", "no_indexed_evidence"}:
            limitations.append(
                "No issuer-linked evidence was indexed for this criterion; "
                "do not interpret this as evidence of absence."
            )
        criteria.append(
            SecGreenwaldCriterionReadiness(
                criterion=criterion,
                topics=topics,
                status=status,
                evidence_count=len(evidence_records),
                candidate_count=len(candidate_records),
                required_sources=required,
                supporting_sources=supporting,
                limitations=tuple(dict.fromkeys(limitations)),
            )
        )

    automated_inputs = _automated_input_readiness(
        metric_candidates,
        unified_metric_candidates,
        segment_disclosures,
        segment_table_indexes,
        asset_claim_table_indexes,
        capital_structure_risk,
        fact_version_history,
        capex_reinvestment,
        unusual_items,
        narrative_unusual_items,
        narrative_capex_intent,
    )
    warnings = [*dossier.warnings, *automated_inputs.warnings]
    if coverage is None:
        warnings.append(
            "No SecEvidenceCoverageReport is attached to the dossier; "
            "criterion readiness is based on dossier records only."
        )
    else:
        warnings.extend(coverage.warnings)

    return SecGreenwaldReadinessReport(
        issuer_cik=dossier.issuer_cik,
        issuer_name=dossier.issuer_name,
        criteria=tuple(criteria),
        coverage_snapshot_sha256=(
            None if coverage is None else coverage.snapshot_sha256
        ),
        warnings=tuple(dict.fromkeys(warnings)),
        automated_inputs=automated_inputs,
    )


__all__ = [
    "CriterionReadinessStatus",
    "GreenwaldCriterion",
    "SecGreenwaldAutomatedInputReadiness",
    "SecGreenwaldCriterionReadiness",
    "SecGreenwaldReadinessReport",
    "SecGreenwaldSourceReadiness",
    "SourceReadinessStatus",
    "assess_sec_greenwald_readiness",
]
