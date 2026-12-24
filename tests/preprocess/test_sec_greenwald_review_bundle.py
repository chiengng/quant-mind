"""Tests for the source-preserving SEC Greenwald review bundle."""

import unittest
from datetime import date
from decimal import Decimal

from quantmind.preprocess.sec_edgar import SecFact
from quantmind.preprocess.sec_greenwald_review_bundle import (
    build_sec_greenwald_review_bundle,
)


def fact(cik: str = "1", tag: str = "GoodwillImpairmentLoss") -> SecFact:
    return SecFact(
        cik=cik,
        taxonomy="us-gaap",
        tag=tag,
        label=tag,
        value=Decimal("10"),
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


class SecGreenwaldReviewBundleTests(unittest.TestCase):
    def test_builds_independent_reviews_and_preserves_original_fact(self):
        source = fact()
        bundle = build_sec_greenwald_review_bundle((source,))
        self.assertEqual(bundle.issuer_cik, "0000000001")
        self.assertEqual(bundle.fact_count, 1)
        self.assertEqual(len(bundle.unusual_items.leads), 1)
        self.assertIs(bundle.unusual_items.leads[0].fact, source)
        self.assertIsNone(bundle.dimensional_taxonomy)
        self.assertTrue(any("not supplied" in item for item in bundle.warnings))

    def test_rejects_mixed_issuer_facts(self):
        with self.assertRaisesRegex(ValueError, "one issuer"):
            build_sec_greenwald_review_bundle((fact("1"), fact("2")))

    def test_rejects_expected_issuer_mismatch(self):
        with self.assertRaisesRegex(ValueError, "expected issuer"):
            build_sec_greenwald_review_bundle((fact("1"),), expected_cik="2")

    def test_empty_facts_are_unknown_not_zero(self):
        bundle = build_sec_greenwald_review_bundle((), expected_cik="1")
        self.assertEqual(bundle.issuer_cik, "0000000001")
        self.assertEqual(bundle.fact_count, 0)
        self.assertTrue(
            any("unknown coverage" in item for item in bundle.warnings)
        )
        self.assertEqual(bundle.unusual_items.leads, ())
        self.assertTrue(
            any(
                "not evidence" in item for item in bundle.unusual_items.warnings
            )
        )


if __name__ == "__main__":
    unittest.main()
