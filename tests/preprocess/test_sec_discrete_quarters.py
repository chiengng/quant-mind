"""Tests for conservative SEC discrete-quarter derivation."""

import unittest
from datetime import date
from decimal import Decimal

from quantmind.preprocess.sec_discrete_quarters import (
    derive_sec_discrete_quarter_candidates,
)
from quantmind.preprocess.sec_edgar import SecFact


def fact(
    *,
    value: str,
    start: date = date(2024, 1, 1),
    end: date,
    accession: str,
    filed: date,
    fiscal_period: str,
    form: str,
    cik: str = "0000000001",
    tag: str = "Revenues",
    unit: str = "USD",
    fiscal_year: int = 2024,
):
    return SecFact(
        cik=cik,
        taxonomy="us-gaap",
        tag=tag,
        label="Revenue",
        value=Decimal(value),
        unit=unit,
        start=start,
        end=end,
        accession_number=accession,
        form=form,
        filed=filed,
        fiscal_year=fiscal_year,
        fiscal_period=fiscal_period,
        frame=None,
    )


class SecDiscreteQuarterTests(unittest.TestCase):
    def test_q2_is_ytd_less_q1_and_keeps_both_source_facts(self):
        q1 = fact(
            value="100",
            end=date(2024, 3, 31),
            accession="q1",
            filed=date(2024, 5, 1),
            fiscal_period="Q1",
            form="10-Q",
        )
        q2 = fact(
            value="260",
            end=date(2024, 6, 30),
            accession="q2",
            filed=date(2024, 8, 1),
            fiscal_period="Q2",
            form="10-Q",
        )
        result = derive_sec_discrete_quarter_candidates((q1, q2))
        self.assertEqual(len(result.candidates), 1)
        candidate = result.candidates[0]
        self.assertEqual(candidate.discrete_value, Decimal("160"))
        self.assertEqual(candidate.status, "candidate")
        self.assertIs(candidate.current_fact, q2)
        self.assertIs(candidate.prior_fact, q1)
        self.assertEqual(candidate.current_accession, "q2")
        self.assertEqual(candidate.prior_accession, "q1")

    def test_q3_and_q4_use_adjacent_ytd_periods(self):
        q2 = fact(
            value="260",
            end=date(2024, 6, 30),
            accession="q2",
            filed=date(2024, 8, 1),
            fiscal_period="Q2",
            form="10-Q",
        )
        q3 = fact(
            value="390",
            end=date(2024, 9, 30),
            accession="q3",
            filed=date(2024, 11, 1),
            fiscal_period="Q3",
            form="10-Q",
        )
        fy = fact(
            value="550",
            end=date(2024, 12, 31),
            accession="fy",
            filed=date(2025, 2, 15),
            fiscal_period="FY",
            form="10-K",
        )
        result = derive_sec_discrete_quarter_candidates((q2, q3, fy))
        self.assertEqual(
            [
                (item.fiscal_period, item.discrete_value)
                for item in result.candidates
            ],
            [("FY", Decimal("160")), ("Q3", Decimal("130"))],
        )

    def test_different_issuers_units_tags_or_period_starts_do_not_pair(
        self,
    ):
        q1 = fact(
            value="100",
            end=date(2024, 3, 31),
            accession="q1",
            filed=date(2024, 5, 1),
            fiscal_period="Q1",
            form="10-Q",
        )
        q2 = fact(
            value="260",
            end=date(2024, 6, 30),
            accession="q2",
            filed=date(2024, 8, 1),
            fiscal_period="Q2",
            form="10-Q",
            cik="0000000002",
        )
        result = derive_sec_discrete_quarter_candidates((q1, q2))
        self.assertEqual(result.candidates, ())

    def test_later_filed_prior_amendment_is_not_used(
        self,
    ):
        q1 = fact(
            value="100",
            end=date(2024, 3, 31),
            accession="q1",
            filed=date(2024, 5, 1),
            fiscal_period="Q1",
            form="10-Q",
        )
        q2 = fact(
            value="260",
            end=date(2024, 6, 30),
            accession="q2",
            filed=date(2024, 8, 1),
            fiscal_period="Q2",
            form="10-Q",
        )
        q1_amended = fact(
            value="110",
            end=date(2024, 3, 31),
            accession="q1-amended",
            filed=date(2024, 9, 1),
            fiscal_period="Q1",
            form="10-Q/A",
        )
        result = derive_sec_discrete_quarter_candidates((q1, q2, q1_amended))
        self.assertEqual(len(result.candidates), 1)
        self.assertEqual(result.candidates[0].discrete_value, Decimal("160"))
        self.assertEqual(result.candidates[0].status, "candidate")

    def test_conflicting_current_versions_are_not_selected(self):
        q1 = fact(
            value="100",
            end=date(2024, 3, 31),
            accession="q1",
            filed=date(2024, 5, 1),
            fiscal_period="Q1",
            form="10-Q",
        )
        q2 = fact(
            value="260",
            end=date(2024, 6, 30),
            accession="q2",
            filed=date(2024, 8, 1),
            fiscal_period="Q2",
            form="10-Q",
        )
        q2_amended = fact(
            value="270",
            end=date(2024, 6, 30),
            accession="q2-amended",
            filed=date(2024, 9, 1),
            fiscal_period="Q2",
            form="10-Q/A",
        )
        result = derive_sec_discrete_quarter_candidates((q1, q2, q2_amended))
        self.assertEqual(len(result.candidates), 2)
        self.assertTrue(
            all(
                item.status == "conflicting_candidates"
                for item in result.candidates
            )
        )
        self.assertTrue(any("different" in w for w in result.warnings))

    def test_instant_and_incompatible_periods_are_not_subtracted(self):
        instant = fact(
            value="100",
            start=None,
            end=date(2024, 3, 31),
            accession="q1",
            filed=date(2024, 5, 1),
            fiscal_period="Q1",
            form="10-Q",
        )
        q2 = fact(
            value="260",
            end=date(2024, 6, 30),
            accession="q2",
            filed=date(2024, 8, 1),
            fiscal_period="Q2",
            form="10-Q",
        )
        result = derive_sec_discrete_quarter_candidates((instant, q2))
        self.assertEqual(result.candidates, ())
        self.assertTrue(result.warnings)

    def test_later_filed_prior_period_is_not_used(self):
        q1 = fact(
            value="100",
            end=date(2024, 3, 31),
            accession="q1",
            filed=date(2024, 9, 1),
            fiscal_period="Q1",
            form="10-Q/A",
        )
        q2 = fact(
            value="260",
            end=date(2024, 6, 30),
            accession="q2",
            filed=date(2024, 8, 1),
            fiscal_period="Q2",
            form="10-Q",
        )
        result = derive_sec_discrete_quarter_candidates((q1, q2))
        self.assertEqual(result.candidates, ())


    def test_53_week_445_fiscal_calendar_uses_reported_dates(self):
        # A retail-style 53-week fiscal year: 2023-10-01 through 2024-10-05.
        q1 = fact(
            value="80",
            start=date(2023, 10, 1),
            end=date(2023, 12, 30),
            accession="retail-q1",
            filed=date(2024, 2, 8),
            fiscal_period="Q1",
            form="10-Q",
        )
        q2 = fact(
            value="200",
            start=date(2023, 10, 1),
            end=date(2024, 3, 30),
            accession="retail-q2",
            filed=date(2024, 5, 9),
            fiscal_period="Q2",
            form="10-Q",
        )
        q3 = fact(
            value="310",
            start=date(2023, 10, 1),
            end=date(2024, 6, 29),
            accession="retail-q3",
            filed=date(2024, 8, 8),
            fiscal_period="Q3",
            form="10-Q",
        )
        fy = fact(
            value="450",
            start=date(2023, 10, 1),
            end=date(2024, 10, 5),
            accession="retail-fy",
            filed=date(2024, 12, 5),
            fiscal_period="FY",
            form="10-K",
        )

        result = derive_sec_discrete_quarter_candidates((q1, q2, q3, fy))
        self.assertEqual(
            {
                (item.fiscal_period, item.discrete_value)
                for item in result.candidates
            },
            {
                ("Q2", Decimal("120")),
                ("Q3", Decimal("110")),
                ("FY", Decimal("140")),
            },
        )
        self.assertTrue(
            all(item.status == "candidate" for item in result.candidates)
        )
        self.assertTrue(
            all(
                item.current_fact.start == date(2023, 10, 1)
                for item in result.candidates
            )
        )

    def test_52_week_fiscal_year_allows_non_december_year_end(self):
        q1 = fact(
            value="40",
            start=date(2024, 1, 1),
            end=date(2024, 3, 31),
            accession="f52-q1",
            filed=date(2024, 5, 1),
            fiscal_period="Q1",
            form="10-Q",
        )
        q2 = fact(
            value="90",
            start=date(2024, 1, 1),
            end=date(2024, 6, 30),
            accession="f52-q2",
            filed=date(2024, 8, 1),
            fiscal_period="Q2",
            form="10-Q",
        )
        q3 = fact(
            value="140",
            start=date(2024, 1, 1),
            end=date(2024, 9, 29),
            accession="f52-q3",
            filed=date(2024, 11, 1),
            fiscal_period="Q3",
            form="10-Q",
        )
        fy = fact(
            value="200",
            start=date(2024, 1, 1),
            end=date(2024, 12, 29),
            accession="f52-fy",
            filed=date(2025, 2, 15),
            fiscal_period="FY",
            form="10-K",
        )
        result = derive_sec_discrete_quarter_candidates((q1, q2, q3, fy))
        self.assertEqual(
            {
                (item.fiscal_period, item.discrete_value)
                for item in result.candidates
            },
            {
                ("Q2", Decimal("50")),
                ("Q3", Decimal("50")),
                ("FY", Decimal("60")),
            },
        )

    def test_short_stub_annual_period_is_not_a_full_fiscal_year(self):
        stub = fact(
            value="125",
            start=date(2024, 1, 1),
            end=date(2024, 10, 31),
            accession="stub-fy",
            filed=date(2024, 12, 1),
            fiscal_period="FY",
            form="10-K",
        )
        result = derive_sec_discrete_quarter_candidates((stub,))
        self.assertEqual(result.candidates, ())


if __name__ == "__main__":
    unittest.main()
