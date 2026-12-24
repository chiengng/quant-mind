"""Example of discovering segment/business-mix tables for analyst review."""

from quantmind.preprocess.sec_greenwald_segment_tables import (
    discover_sec_greenwald_segment_tables,
)


def review_segment_tables(table_index):
    """Return source-preserving segment/business-mix table leads."""
    return discover_sec_greenwald_segment_tables(table_index)


# review = review_segment_tables(filing_table_index)
# for candidate in review.candidates:
#     print(
#         candidate.table.accession_number,
#         candidate.table.caption,
#         candidate.dimensions,
#         candidate.table.source_url,
#         candidate.warnings,
#     )
