"""Build and compare SEC evidence coverage snapshots."""

from datetime import date

from quantmind.configs import SecFinancialsCfg
from quantmind.flows import collect_sec_financials
from quantmind.preprocess import (
    compare_sec_evidence_coverage,
    index_sec_evidence_coverage,
)


def main() -> None:
    """Compare two previously collected snapshots after the user persists them."""
    # Replace these illustrative names with previously collected, persisted
    # SecFinancials values from the user's own storage layer.
    previous_financials = ...  # SecFinancials
    refreshed_financials = ...  # SecFinancials

    previous = index_sec_evidence_coverage(
        financials=previous_financials,
        requested_forms=("10-K", "10-K/A", "10-Q", "10-Q/A"),
        start_date=date(2015, 1, 1),
    )
    current = index_sec_evidence_coverage(
        financials=refreshed_financials,
        requested_forms=("10-K", "10-K/A", "10-Q", "10-Q/A"),
        start_date=date(2015, 1, 1),
    )
    diff = compare_sec_evidence_coverage(previous, current)
    print("new accessions:", diff.newly_observed_accessions)
    print("changed source hashes:", diff.changed_artifacts)
    print("no longer observed:", diff.no_longer_observed_accessions)


if __name__ == "__main__":
    main()
