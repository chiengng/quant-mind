"""Tests for source-indexed Greenwald valuation input candidates."""

from datetime import date
from decimal import Decimal

from quantmind.preprocess.sec_edgar import SecFact, SecSource
from quantmind.preprocess.sec_greenwald_metric_candidates import (
    MetricMappingStatus,
    SecGreenwaldMetricCandidate,
    SecGreenwaldMetricCandidateGroup,
    SecGreenwaldMetricCandidateReview,
    SecGreenwaldMetricDefinition,
)
from quantmind.preprocess.sec_greenwald_segment_disclosures import (
    SecGreenwaldSegmentDisclosureReview,
)
from quantmind.preprocess.sec_greenwald_valuation_inputs import (
    build_sec_greenwald_valuation_input_review,
)


def fact(tag: str) -> SecFact:
    return SecFact(
        cik="0000001234",
        taxonomy="us-gaap",
        tag=tag,
        label=tag,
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


def candidate(
    tag: str, metric: str, status: MetricMappingStatus
) -> SecGreenwaldMetricCandidate:
    source_fact = fact(tag)
    mapping = SecGreenwaldMetricDefinition(
        metric=metric,
        taxonomy="us-gaap",
        tag=tag,
        period_type="duration",
        description=f"{metric} candidate",
        mapping_source="test mapping",
    )
    return SecGreenwaldMetricCandidate(
        fact=source_fact,
        metric=metric,
        status=status,
        mapping=mapping,
        taxonomy_concept_qnames=(),
        taxonomy_source_urls=(),
        company_facts_source=SecSource(
            "https://data.sec.gov/api/xbrl/companyfacts/CIK0000001234.json",
            "a" * 64,
            "2026-12-24T12:00:00+00:00",
        ),
        warnings=(),
    )


def test_builds_family_input_buckets_without_selecting_facts():
    mapped_revenue = candidate("Revenues", "revenue", "mapped")
    provisional_ppe = candidate(
        "PropertyPlantAndEquipmentNet",
        "property_plant_equipment_net",
        "taxonomy_not_supplied",
    )
    review = SecGreenwaldMetricCandidateReview(
        candidates=(mapped_revenue, provisional_ppe),
        unmapped_facts=(),
        warnings=(),
        groups=(
            SecGreenwaldMetricCandidateGroup(
                cik="0000001234",
                metric="revenue",
                unit="USD",
                period_start=date(2025, 1, 1),
                period_end=date(2025, 12, 31),
                candidate_indices=(0,),
                tags=("Revenues",),
                accessions=("0000001234-26-000001",),
                missing_accession_count=0,
                status="single_candidate",
            ),
        ),
    )
    segment_review = SecGreenwaldSegmentDisclosureReview(
        candidates=(),
        observation_count=2,
        dimension_count=2,
        warnings=(),
    )

    result = build_sec_greenwald_valuation_input_review(
        review, segment_disclosures=(segment_review,)
    )

    revenue_input = next(
        item for item in result.metric_inputs if item.metric == "revenue"
    )
    ppe_input = next(
        item
        for item in result.metric_inputs
        if item.metric == "property_plant_equipment_net"
    )
    assert revenue_input.status == "available"
    assert revenue_input.candidate_indices == (0,)
    assert revenue_input.group_indices == (0,)
    assert ppe_input.status == "provisional"
    assert ppe_input.candidate_indices == (1,)
    asset_family = next(
        item for item in result.family_reviews if item.family == "asset_value"
    )
    assert asset_family.observed_metric_count == 1
    assert "inventory" in asset_family.missing_metrics
    assert result.segment_filing_count == 1
    assert result.segment_candidate_count == 0
    assert any("unknown, not zero" in item for item in result.warnings)


def test_custom_metric_candidates_are_not_dropped_from_valuation_review():
    custom = candidate("CustomTag", "special_asset_metric", "mapped")
    review = SecGreenwaldMetricCandidateReview(
        candidates=(custom,),
        unmapped_facts=(),
        warnings=(),
    )
    result = build_sec_greenwald_valuation_input_review(review)

    assert result.unassigned_metrics == ("special_asset_metric",)
    assert result.unassigned_candidate_indices == (0,)
    assert any("remain unassigned" in item for item in result.warnings)


def test_missing_reviews_are_unknown_not_zero_or_absent():
    result = build_sec_greenwald_valuation_input_review(None)

    assert result.metric_inputs
    assert result.segment_candidate_count == 0
    assert result.segment_filing_count == 0
    assert any("coverage is unknown" in item for item in result.warnings)
    assert any("unknown, not zero" in item for item in result.warnings)
    franchise = next(
        item
        for item in result.family_reviews
        if item.family == "franchise_quality"
    )
    assert franchise.segment_candidate_count == 0
    assert any("unknown" in item for item in franchise.warnings)


def test_owner_earnings_family_indexes_reported_components_without_adjusting_them():
    metrics = (
        candidate("OperatingIncomeLoss", "operating_income", "mapped"),
        candidate("IncomeTaxExpenseBenefit", "income_tax_expense", "mapped"),
        candidate(
            "DepreciationDepletionAndAmortization",
            "depreciation_amortization",
            "mapped",
        ),
    )
    review = SecGreenwaldMetricCandidateReview(
        candidates=metrics,
        unmapped_facts=(),
        warnings=(),
    )

    result = build_sec_greenwald_valuation_input_review(review)
    owner_earnings = next(
        item
        for item in result.family_reviews
        if item.family == "owner_earnings"
    )
    components = {item.metric: item for item in owner_earnings.metrics}

    assert components["operating_income"].candidate_indices == (0,)
    assert components["income_tax_expense"].candidate_indices == (1,)
    assert components["depreciation_amortization"].candidate_indices == (2,)
    assert components["capital_expenditures"].status == "not_observed"
    assert components["operating_cash_flow"].status == "not_observed"
    assert "capital_expenditures" in owner_earnings.missing_metrics
    assert any("unknown, not zero" in item for item in owner_earnings.warnings)


def test_asset_and_claim_families_expose_extended_components_as_unknown_when_missing():
    result = build_sec_greenwald_valuation_input_review(
        SecGreenwaldMetricCandidateReview(
            candidates=(), unmapped_facts=(), warnings=()
        )
    )
    asset = next(
        item for item in result.family_reviews if item.family == "asset_value"
    )
    claims = next(
        item
        for item in result.family_reviews
        if item.family == "liabilities_and_claims"
    )
    assert "short_term_investments" in asset.missing_metrics
    assert "other_current_assets" in asset.missing_metrics
    assert "deferred_tax_assets" in asset.missing_metrics
    assert "operating_lease_liabilities_current" in claims.missing_metrics
    assert "operating_lease_liabilities_noncurrent" in claims.missing_metrics
    assert "pension_obligations" in claims.missing_metrics
    assert "noncontrolling_interests" in claims.missing_metrics
    assert "preferred_stock_claims" in claims.missing_metrics


def test_working_capital_family_indexes_operating_components_without_netting():
    metrics = (
        candidate(
            "AccountsReceivableNetCurrent", "accounts_receivable", "mapped"
        ),
        candidate("InventoryNet", "inventory", "mapped"),
        candidate("OtherCurrentAssets", "other_current_assets", "mapped"),
        candidate("AccountsPayableCurrent", "accounts_payable", "mapped"),
        candidate(
            "AccruedLiabilitiesCurrent", "accrued_liabilities_current", "mapped"
        ),
    )
    review = SecGreenwaldMetricCandidateReview(
        candidates=metrics, unmapped_facts=(), warnings=()
    )

    result = build_sec_greenwald_valuation_input_review(review)
    working_capital = next(
        item
        for item in result.family_reviews
        if item.family == "working_capital"
    )
    components = {item.metric: item for item in working_capital.metrics}

    assert all(item.status == "available" for item in components.values())
    assert [components[name].candidate_indices for name in components] == [
        (0,),
        (1,),
        (2,),
        (3,),
        (4,),
    ]
    assert working_capital.observed_metric_count == 5
    assert working_capital.missing_metrics == ()
    assert all(item.group_indices == () for item in components.values())
