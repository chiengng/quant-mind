"""Tests for conservative SEC unusual-item review leads."""

import unittest
from datetime import date
from decimal import Decimal

from quantmind.preprocess.sec_edgar import SecFact
from quantmind.preprocess.sec_unusual_items import index_sec_unusual_item_leads


def fact(*, tag: str, taxonomy: str = "us-gaap", value: str = "10") -> SecFact:
    return SecFact(
        cik="0000000001",
        taxonomy=taxonomy,
        tag=tag,
        label=tag,
        value=Decimal(value),
        unit="USD",
        start=date(2024, 1, 1),
        end=date(2024, 12, 31),
        accession_number="0001",
        form="10-K",
        filed=date(2025, 2, 15),
        fiscal_year=2024,
        fiscal_period="FY",
        frame=None,
    )


class SecUnusualItemTests(unittest.TestCase):
    def test_exact_standard_tag_produces_source_preserving_review_lead(self):
        source = fact(tag="GoodwillImpairmentLoss")
        result = index_sec_unusual_item_leads((source,))
        self.assertEqual(len(result.leads), 1)
        self.assertEqual(result.leads[0].category, "impairment")
        self.assertIs(result.leads[0].fact, source)
        self.assertTrue(result.leads[0].review_questions)
        self.assertTrue(\n            any("not a finding" in item for item in result.warnings)\n        )

    def test_custom_taxonomy_and_label_like_tag_are_not_guessed(self):
        result = index_sec_unusual_item_leads(
            (
                fact(tag="GoodwillImpairmentLoss", taxonomy="custom"),
                fact(tag="Impairment expense"),
            )
        )
        self.assertEqual(result.leads, ())
        self.assertTrue(any("not evidence" in item for item in result.warnings))

    def test_all_matching_periods_and_accessions_are_preserved(self):
        first = fact(tag="RestructuringCharges", value="10")
        second = fact(tag="RestructuringCharges", value="12")
        result = index_sec_unusual_item_leads((second, first))
        self.assertEqual(\n            tuple(item.fact for item in result.leads), (first, second)\n        )


if __name__ == "__main__":
    unittest.main()
