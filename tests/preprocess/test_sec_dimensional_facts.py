"""Tests for source-preserving SEC dimensional fact inventory."""

import unittest
from decimal import Decimal

from quantmind.preprocess.sec_dimensional_facts import (
    inventory_inline_dimensional_facts,
)
from quantmind.preprocess.sec_inline_xbrl import (
    InlineXbrlContext,
    InlineXbrlData,
    InlineXbrlDimension,
    InlineXbrlFact,
)


class SecDimensionalFactInventoryTests(unittest.TestCase):
    def test_inventory_preserves_fact_context_dimensions_and_period(self):
        context = InlineXbrlContext(
            id="segment-context",
            entity_scheme="http://www.sec.gov/CIK",
            entity_identifier="0000000001",
            period_start="2026-01-01",
            period_end="2026-09-30",
            period_instant=None,
            dimensions=(
                InlineXbrlDimension(
                    axis="us-gaap:StatementBusinessSegmentsAxis",
                    member="issuer:NorthAmericaMember",
                    kind="explicit",
                    location="segment",
                    axis_expanded="http://fasb.org/us-gaap/2026:StatementBusinessSegmentsAxis",
                    member_expanded="https://example.com/issuer:NorthAmericaMember",
                ),
            ),
        )
        fact = InlineXbrlFact(
            id="fact-1",
            name="us-gaap:RevenueFromContractWithCustomerExcludingAssessedTax",
            fact_type="nonfraction",
            context_ref="segment-context",
            unit_ref="USD",
            raw_value="125000000",
            decimal_value=Decimal("125000000"),
            decimals="-3",
            precision=None,
            scale=0,
            sign=None,
            format=None,
            is_nil=False,
            hidden=False,
            continued_at=None,
            tuple_ref=None,
            tuple_id=None,
            concept_qname="{http://fasb.org/us-gaap/2026}RevenueFromContractWithCustomerExcludingAssessedTax",
        )
        inventory = inventory_inline_dimensional_facts(
            InlineXbrlData(
                contexts=(context,),
                units=(),
                facts=(fact,),
                warnings=(),
            )
        )
        self.assertEqual(len(inventory.observations), 1)
        observation = inventory.observations[0]
        self.assertEqual(observation.context_ref, "segment-context")
        self.assertEqual(observation.value, Decimal("125000000"))
        self.assertEqual(observation.period_start, "2026-01-01")
        self.assertEqual(observation.period_end, "2026-09-30")
        self.assertFalse(observation.period_forever)
        self.assertEqual(
            observation.dimensions[0].member, "issuer:NorthAmericaMember"
        )
        self.assertEqual(
            inventory.dimension_axes,
            ("us-gaap:StatementBusinessSegmentsAxis",),
        )

    def test_inventory_preserves_forever_period_context(self):
        context = InlineXbrlContext(
            id="forever-context",
            entity_scheme=None,
            entity_identifier=None,
            period_start=None,
            period_end=None,
            period_instant=None,
            dimensions=(
                InlineXbrlDimension(
                    axis="issuer:ProductAxis",
                    member="issuer:AllProductsMember",
                    kind="explicit",
                    location="segment",
                ),
            ),
            period_forever=True,
        )
        fact = InlineXbrlFact(
            id="forever-fact",
            name="issuer:ProductCount",
            fact_type="nonfraction",
            context_ref="forever-context",
            unit_ref=None,
            raw_value="all",
            decimal_value=None,
            decimals=None,
            precision=None,
            scale=None,
            sign=None,
            format=None,
            is_nil=False,
            hidden=False,
            continued_at=None,
            tuple_ref=None,
            tuple_id=None,
        )
        inventory = inventory_inline_dimensional_facts(
            InlineXbrlData(
                contexts=(context,),
                units=(),
                facts=(fact,),
                warnings=(),
            )
        )
        observation = inventory.observations[0]
        self.assertTrue(observation.period_forever)
        self.assertIsNone(observation.period_start)
        self.assertIsNone(observation.period_end)
        self.assertIsNone(observation.period_instant)


    def test_inventory_does_not_invent_values_or_drop_nil_facts(self):
        context = InlineXbrlContext(
            id="nil-context",
            entity_scheme=None,
            entity_identifier=None,
            period_start=None,
            period_end=None,
            period_instant="2026-09-30",
            dimensions=(
                InlineXbrlDimension(
                    axis="issuer:ProductAxis",
                    member="issuer:UnknownProductMember",
                    kind="typed",
                    location="scenario",
                ),
            ),
        )
        fact = InlineXbrlFact(
            id=None,
            name="issuer:SegmentRevenue",
            fact_type="nonfraction",
            context_ref="nil-context",
            unit_ref="USD",
            raw_value="",
            decimal_value=None,
            decimals=None,
            precision=None,
            scale=None,
            sign=None,
            format=None,
            is_nil=True,
            hidden=False,
            continued_at=None,
            tuple_ref=None,
            tuple_id=None,
        )
        inventory = inventory_inline_dimensional_facts(
            InlineXbrlData(
                contexts=(context,),
                units=(),
                facts=(fact,),
                warnings=(),
            )
        )
        self.assertEqual(len(inventory.observations), 1)
        self.assertTrue(inventory.observations[0].is_nil)
        self.assertIsNone(inventory.observations[0].value)

    def test_inventory_warns_for_unresolved_fact_unit(self):
        context = InlineXbrlContext(
            id="dimension-context",
            entity_scheme=None,
            entity_identifier=None,
            period_start=None,
            period_end=None,
            period_instant="2026-09-30",
            dimensions=(
                InlineXbrlDimension(
                    axis="issuer:ProductAxis",
                    member="issuer:UnknownProductMember",
                    kind="typed",
                    location="scenario",
                ),
            ),
        )
        fact = InlineXbrlFact(
            id="orphan-unit",
            name="issuer:SegmentRevenue",
            fact_type="nonfraction",
            context_ref="dimension-context",
            unit_ref="missing-unit",
            raw_value="100",
            decimal_value=Decimal("100"),
            decimals="0",
            precision=None,
            scale=0,
            sign=None,
            format=None,
            is_nil=False,
            hidden=False,
            continued_at=None,
            tuple_ref=None,
            tuple_id=None,
        )
        inventory = inventory_inline_dimensional_facts(
            InlineXbrlData(
                contexts=(context,),
                units=(),
                facts=(fact,),
                warnings=(),
            )
        )
        self.assertEqual(len(inventory.observations), 1)
        self.assertEqual(inventory.observations[0].unit_ref, "missing-unit")
        self.assertTrue(
            any(
                "unit comparability is unknown" in warning
                for warning in inventory.warnings
            )
        )

    def test_inventory_warns_for_unresolved_fact_context(self):
        fact = InlineXbrlFact(
            id="orphan",
            name="issuer:SegmentRevenue",
            fact_type="nonfraction",
            context_ref="missing-context",
            unit_ref="USD",
            raw_value="100",
            decimal_value=Decimal("100"),
            decimals="0",
            precision=None,
            scale=0,
            sign=None,
            format=None,
            is_nil=False,
            hidden=False,
            continued_at=None,
            tuple_ref=None,
            tuple_id=None,
        )
        inventory = inventory_inline_dimensional_facts(
            InlineXbrlData(
                contexts=(),
                units=(),
                facts=(fact,),
                warnings=(),
            )
        )
        self.assertEqual(inventory.observations, ())
        self.assertEqual(len(inventory.warnings), 1)
        self.assertIn("context reference(s)", inventory.warnings[0])


if __name__ == "__main__":
    unittest.main()
