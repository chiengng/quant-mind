"""Tests for conservative SEC unusual-item review leads."""

import unittest
from datetime import date
from decimal import Decimal
from types import SimpleNamespace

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
        self.assertTrue(
            any("not a finding" in item for item in result.warnings)
        )

    def test_custom_taxonomy_and_label_like_tag_are_not_guessed(self):
        result = index_sec_unusual_item_leads(
            (
                fact(tag="GoodwillImpairmentLoss", taxonomy="custom"),
                fact(tag="Impairment expense"),
            )
        )
        self.assertEqual(result.leads, ())
        self.assertTrue(any("not evidence" in item for item in result.warnings))

    def test_custom_taxonomy_label_creates_discovery_only_candidate(self):
        source = fact(
            tag="SpecialRestructuringCost", taxonomy="issuer", value="15"
        )
        label = SimpleNamespace(
            concept_qname="{https://example.com/issuer}SpecialRestructuringCost",
            language="en",
            text="Special restructuring expense",
            source_url="https://example.com/label.xml",
        )
        concept = SimpleNamespace(
            name="SpecialRestructuringCost", qname=label.concept_qname
        )
        taxonomy = SimpleNamespace(concepts=(concept,), labels=(label,))
        result = index_sec_unusual_item_leads(
            (source,), taxonomies_by_accession={"0001": taxonomy}
        )

        self.assertEqual(len(result.leads), 1)
        lead = result.leads[0]
        self.assertEqual(lead.category, "restructuring")
        self.assertEqual(lead.evidence_kind, "taxonomy_label_candidate")
        self.assertEqual(lead.taxonomy_concept_qname, label.concept_qname)
        self.assertEqual(lead.taxonomy_label, label.text)
        self.assertEqual(lead.taxonomy_source_url, label.source_url)
        self.assertIs(lead.fact, source)
        self.assertTrue(
            any("discovery-only" in item for item in result.warnings)
        )

    def test_custom_taxonomy_label_requires_unique_concept_qname(self):
        source = fact(tag="SpecialImpairment", taxonomy="issuer")
        concepts = (
            SimpleNamespace(
                name="SpecialImpairment", qname="{urn:a}SpecialImpairment"
            ),
            SimpleNamespace(
                name="SpecialImpairment", qname="{urn:b}SpecialImpairment"
            ),
        )
        label = SimpleNamespace(
            concept_qname="{urn:a}SpecialImpairment",
            language="en",
            text="Impairment charge",
            source_url="https://example.com/label.xml",
        )
        result = index_sec_unusual_item_leads(
            (source,),
            taxonomies_by_accession={
                "0001": SimpleNamespace(concepts=concepts, labels=(label,))
            },
        )

        self.assertEqual(result.leads, ())
        self.assertTrue(any("ambiguous" in item for item in result.warnings))

    def test_all_matching_periods_and_accessions_are_preserved(self):
        first = fact(tag="RestructuringCharges", value="10")
        second = fact(tag="RestructuringCharges", value="12")
        result = index_sec_unusual_item_leads((second, first))
        self.assertEqual(
            tuple(item.fact for item in result.leads), (first, second)
        )


if __name__ == "__main__":
    unittest.main()
