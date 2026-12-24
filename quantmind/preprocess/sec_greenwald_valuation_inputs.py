"""Assemble SEC metric and segment evidence into Greenwald input review buckets.

This module indexes candidate evidence for later analyst review. It does not
choose facts, normalize earnings, estimate reproduction cost, or calculate
intrinsic value.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

from quantmind.preprocess.sec_greenwald_ltm import (
    SecGreenwaldLtmReview,
)
from quantmind.preprocess.sec_greenwald_metric_candidates import (
    SecGreenwaldMetricCandidateReview,
)
from quantmind.preprocess.sec_greenwald_segment_disclosures import (
    SecGreenwaldSegmentDisclosureReview,
)

GreenwaldValuationInputFamily = Literal[
    "asset_value",
    "liabilities_and_claims",
    "earnings_power",
    "maintenance_and_reinvestment",
    "share_count",
    "owner_earnings",
    "working_capital",
    "franchise_quality",
]
ValuationMetricInputStatus = Literal[
    "available",
    "provisional",
    "not_observed",
]


@dataclass(frozen=True, slots=True)
class SecGreenwaldValuationMetricInput:
    """Candidate indices for one metric expected by a Greenwald input family."""

    family: GreenwaldValuationInputFamily
    metric: str
    status: ValuationMetricInputStatus
    candidate_indices: tuple[int, ...]
    group_indices: tuple[int, ...]
    candidate_statuses: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class SecGreenwaldValuationFamilyReview:
    """Evidence coverage for one Greenwald valuation input family."""

    family: GreenwaldValuationInputFamily
    metrics: tuple[SecGreenwaldValuationMetricInput, ...]
    observed_metric_count: int
    missing_metrics: tuple[str, ...]
    segment_candidate_count: int
    ltm_candidate_count: int
    ltm_conflict_count: int
    warnings: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class SecGreenwaldValuationInputReview:
    """Source-indexed candidate buckets, not selected valuation inputs."""

    metric_inputs: tuple[SecGreenwaldValuationMetricInput, ...]
    family_reviews: tuple[SecGreenwaldValuationFamilyReview, ...]
    segment_candidate_count: int
    segment_filing_count: int
    warnings: tuple[str, ...]
    unassigned_metrics: tuple[str, ...] = ()
    unassigned_candidate_indices: tuple[int, ...] = ()
    ltm_review: SecGreenwaldLtmReview | None = None


_EXPECTED_METRICS: dict[GreenwaldValuationInputFamily, tuple[str, ...]] = {
    "asset_value": (
        "cash_and_equivalents",
        "short_term_investments",
        "inventory",
        "other_current_assets",
        "deferred_tax_assets",
        "accounts_receivable",
        "property_plant_equipment_net",
        "goodwill",
        "intangible_assets",
        "operating_lease_assets",
        "total_assets",
    ),
    "liabilities_and_claims": (
        "total_liabilities",
        "current_liabilities",
        "accounts_payable",
        "current_debt",
        "long_term_debt",
        "operating_lease_liabilities_current",
        "operating_lease_liabilities_noncurrent",
        "pension_obligations",
        "noncontrolling_interests",
        "preferred_stock_claims",
    ),
    "earnings_power": (
        "revenue",
        "cost_of_revenue",
        "gross_profit",
        "operating_income",
        "net_income",
        "pretax_income",
        "income_tax_expense",
        "interest_expense",
    ),
    "maintenance_and_reinvestment": (
        "operating_cash_flow",
        "capital_expenditures",
        "depreciation_amortization",
    ),
    "share_count": (
        "weighted_average_diluted_shares",
        "common_shares_outstanding",
    ),
    "owner_earnings": (
        "operating_income",
        "income_tax_expense",
        "depreciation_amortization",
        "capital_expenditures",
        "operating_cash_flow",
    ),
    "working_capital": (
        "accounts_receivable",
        "inventory",
        "other_current_assets",
        "accounts_payable",
        "accrued_liabilities_current",
    ),
    "franchise_quality": (),
}


def build_sec_greenwald_valuation_input_review(
    metric_candidates: SecGreenwaldMetricCandidateReview | None,
    *,
    segment_disclosures: (
        tuple[SecGreenwaldSegmentDisclosureReview, ...] | None
    ) = None,
    ltm_review: SecGreenwaldLtmReview | None = None,
) -> SecGreenwaldValuationInputReview:
    """Group candidate indices by valuation purpose without choosing facts."""
    candidate_indices_by_metric: dict[str, list[int]] = {}
    candidate_statuses_by_metric: dict[str, set[str]] = {}
    group_indices_by_metric: dict[str, list[int]] = {}
    unassigned_candidate_indices: list[int] = []
    warnings: list[str] = []
    expected_metrics = {
        metric for metrics in _EXPECTED_METRICS.values() for metric in metrics
    }

    if metric_candidates is None:
        warnings.append(
            "No metric candidate review was supplied; valuation input "
            "coverage is unknown, not zero."
        )
    else:
        warnings.extend(metric_candidates.warnings)
        for index, candidate in enumerate(metric_candidates.candidates):
            if candidate.metric is None:
                continue
            if candidate.metric not in expected_metrics:
                unassigned_candidate_indices.append(index)
                continue
            candidate_indices_by_metric.setdefault(candidate.metric, []).append(
                index
            )
            candidate_statuses_by_metric.setdefault(
                candidate.metric, set()
            ).add(candidate.status)
        for index, group in enumerate(metric_candidates.groups):
            group_indices_by_metric.setdefault(group.metric, []).append(index)

    if ltm_review is None:
        warnings.append(
            "Rolling LTM review was not supplied; earnings-power period "
            "coverage is unknown."
        )
    else:
        warnings.extend(ltm_review.warnings)

    segment_candidate_count = 0
    segment_filing_count = 0
    if segment_disclosures is None:
        warnings.append(
            "No segment disclosure reviews were supplied; franchise/business "
            "mix input coverage is unknown."
        )
    else:
        segment_filing_count = len(segment_disclosures)
        segment_candidate_count = sum(
            len(item.candidates) for item in segment_disclosures
        )
        for review in segment_disclosures:
            warnings.extend(review.warnings)
        if not segment_disclosures:
            warnings.append(
                "No filing-level segment reviews were supplied; franchise "
                "business-mix coverage is unknown, not absent."
            )
        elif segment_candidate_count == 0:
            warnings.append(
                "Filing-level segment reviews were supplied but produced no "
                "segment candidates; disclosure coverage remains unresolved."
            )

    metric_inputs: list[SecGreenwaldValuationMetricInput] = []
    family_reviews: list[SecGreenwaldValuationFamilyReview] = []
    for family, expected_metrics in _EXPECTED_METRICS.items():
        family_inputs: list[SecGreenwaldValuationMetricInput] = []
        missing_metrics: list[str] = []
        family_warnings: list[str] = []
        for metric in expected_metrics:
            candidate_indices = tuple(
                candidate_indices_by_metric.get(metric, ())
            )
            group_indices = tuple(group_indices_by_metric.get(metric, ()))
            statuses = tuple(
                sorted(candidate_statuses_by_metric.get(metric, set()))
            )
            if not candidate_indices:
                status: ValuationMetricInputStatus = "not_observed"
                missing_metrics.append(metric)
                family_warnings.append(
                    f"No candidate was observed for {metric!r}; coverage is "
                    "unknown, not zero or evidence that the metric is absent."
                )
            elif statuses == ("mapped",):
                status = "available"
            else:
                status = "provisional"
                family_warnings.append(
                    f"Metric {metric!r} has provisional or unmapped taxonomy "
                    "validation statuses; analyst review is required."
                )
            family_inputs.append(
                SecGreenwaldValuationMetricInput(
                    family=family,
                    metric=metric,
                    status=status,
                    candidate_indices=candidate_indices,
                    group_indices=group_indices,
                    candidate_statuses=statuses,
                )
            )
        metric_inputs.extend(family_inputs)
        family_segment_count = (
            segment_candidate_count if family == "franchise_quality" else 0
        )
        family_ltm_candidate_count = (
            len(ltm_review.candidates)
            if family == "earnings_power" and ltm_review is not None
            else 0
        )
        family_ltm_conflict_count = (
            sum(
                item.status == "conflicting_candidates"
                for item in ltm_review.candidates
            )
            if family == "earnings_power" and ltm_review is not None
            else 0
        )
        if family == "earnings_power" and ltm_review is not None:
            if not ltm_review.candidates:
                family_warnings.append(
                    "No rolling LTM candidates were observed; earnings-power "
                    "period coverage remains unknown, not zero."
                )
            if family_ltm_conflict_count:
                family_warnings.append(
                    "Rolling LTM candidate conflicts remain unresolved; "
                    "no earnings-power amount was selected."
                )
        if family == "franchise_quality" and segment_disclosures is None:
            family_warnings.append(
                "Segment/business-mix evidence was not supplied; franchise "
                "input coverage is unknown."
            )
        if family == "franchise_quality" and segment_disclosures == ():
            family_warnings.append(
                "No filing-level segment reviews were supplied; franchise "
                "input coverage is unknown, not absent."
            )
        elif (
            family == "franchise_quality"
            and segment_disclosures is not None
            and segment_candidate_count == 0
        ):
            family_warnings.append(
                "Filing-level segment reviews produced no candidates; "
                "franchise input coverage remains unresolved."
            )
        family_reviews.append(
            SecGreenwaldValuationFamilyReview(
                family=family,
                metrics=tuple(family_inputs),
                observed_metric_count=sum(
                    item.status != "not_observed" for item in family_inputs
                ),
                missing_metrics=tuple(missing_metrics),
                segment_candidate_count=family_segment_count,
                ltm_candidate_count=family_ltm_candidate_count,
                ltm_conflict_count=family_ltm_conflict_count,
                warnings=tuple(dict.fromkeys(family_warnings)),
            )
        )
        warnings.extend(family_warnings)

    unassigned_metric_names: set[str] = set()
    if metric_candidates is not None:
        for index in unassigned_candidate_indices:
            metric = metric_candidates.candidates[index].metric
            if metric is not None:
                unassigned_metric_names.add(metric)
    unassigned_metrics = tuple(sorted(unassigned_metric_names))
    if unassigned_metrics:
        warnings.append(
            "Metric candidates use explicitly mapped names outside the current "
            f"Greenwald input registry ({', '.join(unassigned_metrics)}); they "
            "remain unassigned for analyst review."
        )
    return SecGreenwaldValuationInputReview(
        metric_inputs=tuple(metric_inputs),
        family_reviews=tuple(family_reviews),
        segment_candidate_count=segment_candidate_count,
        segment_filing_count=segment_filing_count,
        warnings=tuple(dict.fromkeys(warnings)),
        unassigned_metrics=unassigned_metrics,
        unassigned_candidate_indices=tuple(unassigned_candidate_indices),
        ltm_review=ltm_review,
    )


__all__ = [
    "GreenwaldValuationInputFamily",
    "SecGreenwaldValuationFamilyReview",
    "SecGreenwaldValuationInputReview",
    "SecGreenwaldValuationMetricInput",
    "ValuationMetricInputStatus",
    "build_sec_greenwald_valuation_input_review",
]
