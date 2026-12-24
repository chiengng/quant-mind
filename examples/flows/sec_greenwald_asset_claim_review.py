"""Example of reviewing asset-value and enterprise-claim evidence."""

from quantmind.preprocess.sec_greenwald_valuation_inputs import (
    build_sec_greenwald_valuation_input_review,
)


def review_asset_value_evidence(metric_candidate_review):
    """Return source-indexed asset and claim candidates without netting them."""
    return build_sec_greenwald_valuation_input_review(metric_candidate_review)


# review = review_asset_value_evidence(metric_candidate_review)
# for family in review.family_reviews:
#     if family.family in {"asset_value", "liabilities_and_claims"}:
#         for metric in family.metrics:
#             print(metric.metric, metric.status, metric.candidate_indices)
# No balance-sheet netting, fair-value adjustment or claim priority is inferred.
