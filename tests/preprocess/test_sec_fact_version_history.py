"""Tests for accession-aware SEC fact version history."""

import unittest
from datetime import date
from decimal import Decimal

from quantmind.preprocess.sec_edgar import SecFact
from quantmind.preprocess.sec_fact_version_history import (
    index_sec_fact_version_history,
)


def fact(
    value: str,
    accession: str | None,
    filed: date | None,
    *,
    tag: str = "Revenue",
    start: date | None = date(2025, 1, 1),
    end: date = date(2025, 12, 31),
) -> SecFact:
    return SecFact(
        cik="0000000001",
        taxonomy="us-gaap",
        tag=tag,
        label=tag,
        value=Decimal(value),
        unit="USD",
        start=start,
        end=end,
        accession_number=accession,
        form="10-K",
        filed=filed,
        fiscal_year=2025,
        fiscal_period="FY",
        frame="CY2025",
    )


class SecFactVersionHistoryTests(unittest.TestCase):
    def test_detects_changed_value_across_accessions(self):
        history = index_sec_fact_version_history(
            (
                fact("100", "0001-25-000001", date(2026, 2, 1)),
                fact("95", "0001-26-000002", date(2026, 8, 1)),
            )
        )
        self.assertEqual(len(history.versions), 2)
        self.assertEqual(len(history.revision_candidates), 1)
        change = history.revision_candidates[0]
        self.assertEqual(change.distinct_values, ("100", "95"))
        self.assertEqual(
            [item.accession_number for item in change.versions],
            ["0001-25-000001", "0001-26-000002"],
        )

    def test_numeric_values_with_different_decimal_scales_are_equivalent(self):
        history = index_sec_fact_version_history(
            (
                fact("100.0", "0001-25-000001", date(2026, 2, 1)),
                fact("100.00", "0001-26-000002", date(2026, 8, 1)),
            )
        )
        self.assertEqual(len(history.versions), 2)
        self.assertEqual(history.revision_candidates, ())

    def test_same_accession_duplicates_are_not_restatements(self):
        history = index_sec_fact_version_history(
            (
                fact("100", "0001-25-000001", date(2026, 2, 1)),
                fact("95", "0001-25-000001", date(2026, 2, 1)),
            )
        )
        self.assertEqual(len(history.versions), 2)
        self.assertEqual(history.revision_candidates, ())
        self.assertEqual(len(history.same_accession_conflicts), 1)
        conflict = history.same_accession_conflicts[0]
        self.assertEqual(conflict.accession_number, "0001-25-000001")
        self.assertEqual(conflict.distinct_values, ("100", "95"))
        self.assertEqual(len(conflict.versions), 2)

    def test_identical_same_accession_duplicates_are_not_conflicts(self):
        history = index_sec_fact_version_history(
            (
                fact("100.0", "0001-25-000001", date(2026, 2, 1)),
                fact("100.00", "0001-25-000001", date(2026, 2, 1)),
            )
        )
        self.assertEqual(history.same_accession_conflicts, ())

    def test_different_units_and_periods_are_not_compared(self):
        history = index_sec_fact_version_history(
            (
                fact("100", "a", date(2026, 2, 1)),
                fact("95", "b", date(2026, 8, 1), tag="OtherRevenue"),
                fact(
                    "90",
                    "c",
                    date(2026, 9, 1),
                    start=date(2025, 4, 1),
                ),
            )
        )
        self.assertEqual(history.revision_candidates, ())

    def test_missing_accession_or_filed_date_is_warned_and_not_ordered(self):
        history = index_sec_fact_version_history(
            (
                fact("100", None, date(2026, 2, 1)),
                fact("95", "0001-26-000002", None),
            )
        )
        self.assertEqual(history.versions, ())
        self.assertEqual(history.revision_candidates, ())
        self.assertEqual(len(history.warnings), 2)


if __name__ == "__main__":
    unittest.main()
