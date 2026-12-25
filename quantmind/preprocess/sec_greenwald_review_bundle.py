"""Aggregate SEC Greenwald review outputs without adjudicating accounting facts.

The bundle is a source-preserving hand-off: every specialist review remains
available as its original typed object, with its source facts, conflicts and
warnings intact. It assembles candidate valuation-input families but does not
choose canonical values or make valuation decisions.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Mapping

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
)
from quantmind.preprocess.sec_dimensional_taxonomy import (
    SecDimensionalTaxonomyReview,
)
from quantmind.preprocess.sec_discrete_quarters import (
    SecDiscreteQuarterReview,
    derive_sec_discrete_quarter_candidates,
)
from quantmind.preprocess.sec_edgar import SecFact, SecFiling, SecSource
from quantmind.preprocess.sec_fact_version_history import (
    SecFactVersionHistory,
    index_sec_fact_version_history,
)
from quantmind.preprocess.sec_filing_narratives import SecFilingNarrativeSection
from quantmind.preprocess.sec_filing_tables import SecFilingTableIndex
from quantmind.preprocess.sec_greenwald_asset_claim_table_values import (
    SecGreenwaldAssetClaimTableValueReview,
    extract_sec_greenwald_asset_claim_table_values,
)
from quantmind.preprocess.sec_greenwald_asset_claim_tables import (
    SecGreenwaldAssetClaimTableReview,
    discover_sec_greenwald_asset_claim_tables,
)
from quantmind.preprocess.sec_greenwald_ltm import (
    SecGreenwaldLtmReview,
    build_sec_greenwald_ltm_candidates,
)
from quantmind.preprocess.sec_greenwald_margins import (
    SecGreenwaldMarginReview,
)
from quantmind.preprocess.sec_greenwald_metric_candidates import (
    SecGreenwaldMetricCandidateReview,
)
from quantmind.preprocess.sec_greenwald_metric_candidates_unified import (
    SecUnifiedGreenwaldMetricCandidateReview,
)
from quantmind.preprocess.sec_greenwald_readiness import (
    SecGreenwaldReadinessReport,
)
from quantmind.preprocess.sec_greenwald_segment_disclosures import (
    SecGreenwaldSegmentDisclosureReview,
)
from quantmind.preprocess.sec_greenwald_segment_table_values import (
    SecGreenwaldSegmentTableValueReview,
    extract_sec_greenwald_segment_table_values,
)
from quantmind.preprocess.sec_greenwald_segment_tables import (
    SecGreenwaldSegmentTableReview,
    discover_sec_greenwald_segment_tables,
)
from quantmind.preprocess.sec_greenwald_tax_rate import (
    SecGreenwaldTaxRateReview,
)
from quantmind.preprocess.sec_greenwald_valuation_inputs import (
    SecGreenwaldValuationInputReview,
    build_sec_greenwald_valuation_input_review,
)
from quantmind.preprocess.sec_narrative_unusual_items import (
    SecNarrativeUnusualItemReview,
    index_sec_narrative_unusual_item_leads,
)
from quantmind.preprocess.sec_taxonomy import TaxonomyData
from quantmind.preprocess.sec_unusual_items import (
    SecUnusualItemReview,
    index_sec_unusual_item_leads,
)


@dataclass(frozen=True, slots=True)
class SecGreenwaldDimensionalReview:
    """One filing's dimensional review with its filing and taxonomy sources."""

    filing: SecFiling
    inline_source: SecSource | None
    taxonomy_sources: tuple[SecSource, ...]
    review: SecDimensionalTaxonomyReview
    native_source: SecSource | None = None


@dataclass(frozen=True, slots=True)
class SecGreenwaldSegmentReview:
    """One filing's segment candidates with original filing/source provenance."""

    filing: SecFiling
    inline_source: SecSource | None
    taxonomy_sources: tuple[SecSource, ...]
    review: SecGreenwaldSegmentDisclosureReview
    native_source: SecSource | None = None


@dataclass(frozen=True, slots=True)
class SecGreenwaldReviewBundle:
    """Issuer-scoped collection of independent SEC reviews and limitations."""

    issuer_cik: str | None
    fact_count: int
    fact_version_history: SecFactVersionHistory
    discrete_quarters: SecDiscreteQuarterReview
    capex_reinvestment: SecCapexReinvestmentReview
    unusual_items: SecUnusualItemReview
    narrative_unusual_items: SecNarrativeUnusualItemReview
    narrative_capex_intent: SecCapexIntentNarrativeReview
    capital_structure_risk: SecCapitalStructureRiskIndex | None
    dimensional_taxonomy: tuple[SecGreenwaldDimensionalReview, ...] | None
    metric_candidates: SecGreenwaldMetricCandidateReview | None
    unified_metric_candidates: SecUnifiedGreenwaldMetricCandidateReview | None
    margin_review: SecGreenwaldMarginReview | None
    ltm_candidates: SecGreenwaldLtmReview
    valuation_inputs: SecGreenwaldValuationInputReview
    segment_disclosures: tuple[SecGreenwaldSegmentReview, ...] | None
    segment_tables: tuple[SecGreenwaldSegmentTableReview, ...] | None
    segment_table_values: tuple[SecGreenwaldSegmentTableValueReview, ...] | None
    asset_claim_tables: tuple[SecGreenwaldAssetClaimTableReview, ...] | None
    asset_claim_table_values: (
        tuple[SecGreenwaldAssetClaimTableValueReview, ...] | None
    )
    tax_rate_review: SecGreenwaldTaxRateReview | None
    readiness: SecGreenwaldReadinessReport | None
    warnings: tuple[str, ...]


def _cik_key(value: str) -> str:
    digits = value.strip()
    if not digits.isdigit():
        raise ValueError(f"Invalid SEC CIK: {value!r}")
    return digits.zfill(10)


def _merge_review_issuer_cik(
    issuer_cik: str | None,
    values: tuple[str, ...],
    review_name: str,
) -> str | None:
    """Validate an optional review's issuer scope and merge it into the bundle."""
    review_ciks = {_cik_key(value) for value in values}
    if len(review_ciks) > 1:
        raise ValueError(f"{review_name} must belong to one issuer.")
    review_cik = next(iter(review_ciks), None)
    if (
        issuer_cik is not None
        and review_cik is not None
        and issuer_cik != review_cik
    ):
        raise ValueError(
            f"{review_name} CIK does not match the review bundle issuer."
        )
    return issuer_cik or review_cik


def build_sec_greenwald_review_bundle(
    facts: tuple[SecFact, ...],
    *,
    expected_cik: str | None = None,
    capital_structure_risk: SecCapitalStructureRiskIndex | None = None,
    dimensional_taxonomy: tuple[SecGreenwaldDimensionalReview, ...]
    | None = None,
    metric_candidates: SecGreenwaldMetricCandidateReview | None = None,
    unified_metric_candidates: SecUnifiedGreenwaldMetricCandidateReview
    | None = None,
    margin_review: SecGreenwaldMarginReview | None = None,
    ltm_candidates: SecGreenwaldLtmReview | None = None,
    valuation_inputs: SecGreenwaldValuationInputReview | None = None,
    segment_disclosures: tuple[SecGreenwaldSegmentReview, ...] | None = None,
    segment_table_indexes: tuple[SecFilingTableIndex, ...] | None = None,
    asset_claim_table_indexes: tuple[SecFilingTableIndex, ...] | None = None,
    tax_rate_review: SecGreenwaldTaxRateReview | None = None,
    readiness: SecGreenwaldReadinessReport | None = None,
    fact_version_history: SecFactVersionHistory | None = None,
    capex_reinvestment: SecCapexReinvestmentReview | None = None,
    unusual_items: SecUnusualItemReview | None = None,
    narrative_unusual_items: SecNarrativeUnusualItemReview | None = None,
    narrative_capex_intent: SecCapexIntentNarrativeReview | None = None,
    taxonomies_by_accession: Mapping[str, TaxonomyData] | None = None,
    narrative_sections: tuple[SecFilingNarrativeSection, ...] = (),
) -> SecGreenwaldReviewBundle:
    """Build a consistent review bundle from supplied facts and reviews.

    Facts must belong to one issuer. Optional dimensional, metric, segment,
    tax-rate and readiness reviews are preserved as supplied. LTM and
    valuation-input reviews are assembled from the supplied facts and
    specialist evidence when not explicitly provided.
    All source facts and competing candidates remain available through the
    nested review objects. No metric is selected and no accounting adjustment
    or maintenance-capex estimate is inferred.
    """
    fact_ciks = {_cik_key(item.cik) for item in facts}
    if len(fact_ciks) > 1:
        raise ValueError(
            "SEC Greenwald review bundle facts must belong to one issuer."
        )

    issuer_cik = next(iter(fact_ciks), None)
    if expected_cik is not None:
        expected = _cik_key(expected_cik)
        if issuer_cik is not None and issuer_cik != expected:
            raise ValueError(
                "SEC fact CIK does not match the expected issuer CIK."
            )
        issuer_cik = expected

    if capital_structure_risk is not None:
        risk_cik = _cik_key(capital_structure_risk.issuer_cik)
        if issuer_cik is not None and issuer_cik != risk_cik:
            raise ValueError(
                "Capital-structure risk CIK does not match the review bundle issuer."
            )
        issuer_cik = risk_cik

    if readiness is not None:
        readiness_cik = _cik_key(readiness.issuer_cik)
        if issuer_cik is not None and issuer_cik != readiness_cik:
            raise ValueError(
                "Greenwald readiness report CIK does not match the review bundle issuer."
            )
        issuer_cik = readiness_cik

    if segment_table_indexes is not None:
        table_ciks = {
            _cik_key(item.issuer_cik) for item in segment_table_indexes
        }
        if len(table_ciks) > 1:
            raise ValueError(
                "SEC Greenwald segment table indexes must belong to one issuer."
            )
        table_cik = next(iter(table_ciks), None)
        if (
            issuer_cik is not None
            and table_cik is not None
            and issuer_cik != table_cik
        ):
            raise ValueError(
                "SEC segment table index CIK does not match the review bundle issuer."
            )
        if issuer_cik is None and table_cik is not None:
            issuer_cik = table_cik

    if asset_claim_table_indexes is not None:
        asset_claim_ciks = {
            _cik_key(item.issuer_cik) for item in asset_claim_table_indexes
        }
        if len(asset_claim_ciks) > 1:
            raise ValueError(
                "SEC Greenwald asset/claims table indexes must belong to one issuer."
            )
        asset_claim_cik = next(iter(asset_claim_ciks), None)
        if (
            issuer_cik is not None
            and asset_claim_cik is not None
            and issuer_cik != asset_claim_cik
        ):
            raise ValueError(
                "SEC asset/claims table index CIK does not match the review bundle issuer."
            )
        if issuer_cik is None and asset_claim_cik is not None:
            issuer_cik = asset_claim_cik

    if metric_candidates is not None:
        metric_ciks = (
            tuple(item.fact.cik for item in metric_candidates.candidates)
            + tuple(item.cik for item in metric_candidates.unmapped_facts)
            + tuple(item.cik for item in metric_candidates.groups)
        )
        issuer_cik = _merge_review_issuer_cik(
            issuer_cik, metric_ciks, "SEC metric candidate review"
        )
    if margin_review is not None:
        issuer_cik = _merge_review_issuer_cik(
            issuer_cik,
            tuple(item.cik for item in margin_review.contexts),
            "SEC margin review",
        )
    if tax_rate_review is not None:
        issuer_cik = _merge_review_issuer_cik(
            issuer_cik,
            tuple(item.cik for item in tax_rate_review.contexts),
            "SEC tax-rate review",
        )
    if dimensional_taxonomy is not None:
        issuer_cik = _merge_review_issuer_cik(
            issuer_cik,
            tuple(item.filing.cik for item in dimensional_taxonomy),
            "SEC dimensional taxonomy review",
        )
    if segment_disclosures is not None:
        issuer_cik = _merge_review_issuer_cik(
            issuer_cik,
            tuple(item.filing.cik for item in segment_disclosures),
            "SEC segment disclosure review",
        )

    version_history = (
        index_sec_fact_version_history(facts)
        if fact_version_history is None
        else fact_version_history
    )
    issuer_cik = _merge_review_issuer_cik(
        issuer_cik,
        tuple(item.cik for item in version_history.versions),
        "SEC fact version history",
    )
    discrete_quarters = derive_sec_discrete_quarter_candidates(facts)
    if ltm_candidates is None:
        ltm_candidates = build_sec_greenwald_ltm_candidates(
            facts, discrete_quarters
        )
    segment_tables = (
        None
        if segment_table_indexes is None
        else tuple(
            discover_sec_greenwald_segment_tables(index)
            for index in segment_table_indexes
        )
    )
    segment_table_values = (
        None
        if segment_tables is None
        else tuple(
            extract_sec_greenwald_segment_table_values(item)
            for item in segment_tables
        )
    )
    asset_claim_tables = (
        None
        if asset_claim_table_indexes is None
        else tuple(
            discover_sec_greenwald_asset_claim_tables(index)
            for index in asset_claim_table_indexes
        )
    )
    if segment_tables is None:
        warnings_segment_tables = (
            "Segment table discovery inputs were not supplied; table-level "
            "business-mix coverage is unknown.",
        )
    elif not segment_table_indexes:
        warnings_segment_tables = (
            "No filing table indexes were supplied; segment table coverage "
            "is unknown, not evidence of absence.",
        )
    else:
        warnings_segment_tables = tuple(
            warning for review in segment_tables for warning in review.warnings
        )
    warnings_segment_values = (
        ()
        if segment_table_values is None
        else tuple(
            warning
            for review in segment_table_values
            for warning in review.warnings
        )
    )
    if asset_claim_tables is None:
        warnings_asset_claim_tables = (
            "Asset/claims table indexes were not supplied; coverage is unknown.",
        )
    elif not asset_claim_table_indexes:
        warnings_asset_claim_tables = (
            "No asset/claims filing table indexes were supplied; coverage is "
            "unknown, not evidence of absence.",
        )
    else:
        warnings_asset_claim_tables = tuple(
            warning
            for review in asset_claim_tables
            for warning in review.warnings
        )
    asset_claim_table_values = (
        None
        if asset_claim_tables is None
        else tuple(
            extract_sec_greenwald_asset_claim_table_values(item)
            for item in asset_claim_tables
        )
    )
    warnings_asset_claim_values = (
        ()
        if asset_claim_table_values is None
        else tuple(
            warning
            for review in asset_claim_table_values
            for warning in review.warnings
        )
    )
    if valuation_inputs is None:
        segment_reviews = (
            None
            if segment_disclosures is None
            else tuple(item.review for item in segment_disclosures)
        )
        valuation_inputs = build_sec_greenwald_valuation_input_review(
            metric_candidates,
            segment_disclosures=segment_reviews,
            ltm_review=ltm_candidates,
        )
    if capex_reinvestment is None:
        capex_reinvestment = assess_sec_capex_reinvestment(facts)
    issuer_cik = _merge_review_issuer_cik(
        issuer_cik,
        tuple(item.cik for item in capex_reinvestment.candidates),
        "SEC capex reinvestment review",
    )
    if unusual_items is None:
        unusual_items = index_sec_unusual_item_leads(
            facts, taxonomies_by_accession=taxonomies_by_accession
        )
    issuer_cik = _merge_review_issuer_cik(
        issuer_cik,
        tuple(item.fact.cik for item in unusual_items.leads),
        "SEC unusual-item review",
    )
    if narrative_unusual_items is None:
        narrative_unusual_items = index_sec_narrative_unusual_item_leads(
            narrative_sections
        )
    issuer_cik = _merge_review_issuer_cik(
        issuer_cik,
        tuple(
            item.section.issuer_cik for item in narrative_unusual_items.leads
        ),
        "SEC narrative unusual-item review",
    )
    if narrative_capex_intent is None:
        narrative_capex_intent = index_sec_capex_intent_narrative_leads(
            narrative_sections
        )
    issuer_cik = _merge_review_issuer_cik(
        issuer_cik,
        tuple(item.section.issuer_cik for item in narrative_capex_intent.leads),
        "SEC narrative capex-intent review",
    )
    issuer_cik = _merge_review_issuer_cik(
        issuer_cik,
        tuple(item.issuer_cik for item in narrative_sections),
        "SEC narrative unusual-item review",
    )

    warnings = [
        *version_history.warnings,
        *discrete_quarters.warnings,
        *ltm_candidates.warnings,
        *valuation_inputs.warnings,
        *capex_reinvestment.warnings,
        *unusual_items.warnings,
        *narrative_unusual_items.warnings,
        *narrative_capex_intent.warnings,
        *warnings_segment_tables,
        *warnings_segment_values,
        *warnings_asset_claim_tables,
        *warnings_asset_claim_values,
    ]
    if dimensional_taxonomy is None:
        warnings.append(
            "Dimensional fact-to-taxonomy assessment was not supplied; "
            "no conclusion about dimensional coverage or membership is available."
        )
    elif not dimensional_taxonomy:
        warnings.append(
            "No filing-level dimensional reviews were produced. Check Inline "
            "XBRL and taxonomy source coverage; this is not evidence that the "
            "issuer has no dimensional disclosures."
        )
    else:
        for filing_review in dimensional_taxonomy:
            warnings.extend(filing_review.review.warnings)
            if not filing_review.review.assessments:
                warnings.append(
                    f"Filing {filing_review.filing.accession_number} produced "
                    "no dimensional assessments. This is not evidence that "
                    "the issuer has no dimensional disclosures."
                )
    if metric_candidates is None:
        warnings.append(
            "Taxonomy-to-Greenwald metric candidate review was not supplied; "
            "canonical metric mapping coverage is unknown."
        )
    else:
        warnings.extend(metric_candidates.warnings)
    if margin_review is None:
        warnings.append(
            "Reported margin review was not supplied; margin coverage is unknown."
        )
    else:
        warnings.extend(margin_review.warnings)
    if segment_disclosures is None:
        warnings.append(
            "Segment/business-mix disclosure review was not supplied; "
            "segment evidence coverage is unknown."
        )
    elif not segment_disclosures:
        warnings.append(
            "No filing-level segment disclosure reviews were produced. This "
            "is not evidence that the issuer has no segment disclosures."
        )
    else:
        for segment_review in segment_disclosures:
            warnings.extend(segment_review.review.warnings)
    if tax_rate_review is None:
        warnings.append(
            "Reported tax-rate review was not supplied; tax-rate coverage "
            "is unknown."
        )
    else:
        warnings.extend(tax_rate_review.warnings)
    if capital_structure_risk is None:
        warnings.append(
            "Capital-structure and risk evidence was not supplied; risk-lead coverage is unknown."
        )
    else:
        warnings.extend(capital_structure_risk.warnings)
    if unified_metric_candidates is None:
        warnings.append(
            "Unified SEC metric candidate review was not supplied; cross-source "
            "metric discovery and comparison coverage is unknown."
        )
    else:
        warnings.extend(unified_metric_candidates.warnings)

    if readiness is None:
        warnings.append(
            "Greenwald readiness report was not supplied; evidence sufficiency "
            "has not been assessed by this bundle."
        )
    else:
        warnings.extend(readiness.warnings)
    if not facts:
        warnings.append(
            "No SEC Company Facts observations were supplied. This is unknown "
            "coverage, not evidence that the issuer has no relevant financial facts."
        )

    return SecGreenwaldReviewBundle(
        issuer_cik=issuer_cik,
        fact_count=len(facts),
        fact_version_history=version_history,
        discrete_quarters=discrete_quarters,
        capex_reinvestment=capex_reinvestment,
        unusual_items=unusual_items,
        narrative_unusual_items=narrative_unusual_items,
        narrative_capex_intent=narrative_capex_intent,
        capital_structure_risk=capital_structure_risk,
        dimensional_taxonomy=dimensional_taxonomy,
        metric_candidates=metric_candidates,
        unified_metric_candidates=unified_metric_candidates,
        margin_review=margin_review,
        ltm_candidates=ltm_candidates,
        valuation_inputs=valuation_inputs,
        segment_disclosures=segment_disclosures,
        segment_tables=segment_tables,
        segment_table_values=segment_table_values,
        asset_claim_tables=asset_claim_tables,
        asset_claim_table_values=asset_claim_table_values,
        tax_rate_review=tax_rate_review,
        readiness=readiness,
        warnings=tuple(dict.fromkeys(warnings)),
    )


__all__ = [
    "SecGreenwaldDimensionalReview",
    "SecGreenwaldSegmentReview",
    "SecGreenwaldReviewBundle",
    "build_sec_greenwald_review_bundle",
]
