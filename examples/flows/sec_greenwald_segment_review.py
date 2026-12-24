"""Example of building a source-preserving segment review from filing inputs.

The inventory and taxonomy review are produced by the SEC dimensional-fact
and accession-matched taxonomy indexers. This example keeps those stages
explicit so callers can inspect their provenance before segment review.
"""

from quantmind.preprocess.sec_greenwald_segment_disclosures import (
    assess_sec_greenwald_segment_disclosures,
)


def review_segment_business_mix(inventory, taxonomy_review, *, units=()):
    """Return unaggregated segment/business-mix candidates for analyst review."""
    return assess_sec_greenwald_segment_disclosures(
        inventory, taxonomy_review, units=tuple(units)
    )


# review = review_segment_business_mix(
#     dimensional_inventory,
#     accession_matched_taxonomy_review,
#     units=filing_units,
# )
# for candidate in review.candidates:
#     print(
#         candidate.measure_classification,
#         candidate.axis_classification,
#         candidate.observation.period_start,
#         candidate.observation.period_end,
#         candidate.observation.raw_value,
#         candidate.warnings,
#     )
