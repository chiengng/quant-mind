"""Example of reviewing the reported evidence components for owner earnings."""

from quantmind.preprocess.sec_greenwald_valuation_inputs import (
    build_sec_greenwald_valuation_input_review,
)


def owner_earnings_evidence(metric_candidate_review, *, ltm_review=None):
    """Build source-indexed owner-earnings evidence without estimating it."""
    return build_sec_greenwald_valuation_input_review(
        metric_candidate_review, ltm_review=ltm_review
    )


# review = owner_earnings_evidence(metric_candidate_review, ltm_review=ltm_review)
# family = next(
#     item for item in review.family_reviews if item.family == "owner_earnings"
# )
# for component in family.metrics:
#     print(component.metric, component.status, component.candidate_indices)
# No maintenance-capex assumption or owner-earnings amount is calculated.
