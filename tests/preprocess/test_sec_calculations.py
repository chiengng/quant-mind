"""Tests for decimals-aware XBRL calculation diagnostics."""

import unittest
from dataclasses import replace
from decimal import Decimal
from types import SimpleNamespace

from quantmind.preprocess.sec_calculations import (
    CalculationFactRecord,
    calculation_facts_from_inline,
    calculation_facts_from_instance,
    check_calculation_relationships,
    check_inline_calculations,
    check_instance_calculations,
)
from quantmind.preprocess.sec_taxonomy import TaxonomyRelationship

ARCROLE = "http://www.xbrl.org/2003/arcrole/summation-item"
CONTEXT = (
    "https://www.sec.gov/CIK",
    "0000123456",
    "2024-01-01",
    "2024-12-31",
    None,
    False,
    (),
)
UNIT = ("measure", ("{http://www.xbrl.org/2003/iso4217}USD",))


def arc(parent: str, child: str, weight: str = "1") -> TaxonomyRelationship:
    return TaxonomyRelationship(
        network="calculation",
        link_role="urn:role:statement",
        arcrole=ARCROLE,
        arc_name="calculationArc",
        from_qname=parent,
        to_qname=child,
        from_href=f"issuer.xsd#{parent.rsplit('}', 1)[-1]}",
        to_href=f"issuer.xsd#{child.rsplit('}', 1)[-1]}",
        order=None,
        weight=weight,
        preferred_label=None,
        use=None,
        priority=None,
        closed=None,
        context_element=None,
        target_role=None,
        usable=None,
        source_url=(
            "https://www.sec.gov/Archives/edgar/data/1/acc/issuer_cal.xml"
        ),
    )


def fact(
    key: str,
    concept: str,
    value: str | None,
    *,
    decimals: str | None = "0",
    context: tuple[object, ...] | None = CONTEXT,
    unit: tuple[object, ...] | None = UNIT,
    is_nil: bool = False,
) -> CalculationFactRecord:
    return CalculationFactRecord(
        fact_key=key,
        concept_qname=concept,
        context_signature=context,
        unit_signature=unit,
        value=Decimal(value) if value is not None else None,
        decimals=decimals,
        precision=None,
        is_nil=is_nil,
        source_reference=key,
    )


class CalculationDiagnosticsTests(unittest.TestCase):
    def setUp(self):
        self.parent = "{urn:example}Total"
        self.first = "{urn:example}PartA"
        self.second = "{urn:example}PartB"
        self.relationships = (
            arc(self.parent, self.first),
            arc(self.parent, self.second),
        )

    def test_consistent_total_uses_decimals_rounding_intervals(self):
        result = check_calculation_relationships(
            self.relationships,
            (
                fact("total", self.parent, "100"),
                fact("part-a", self.first, "60"),
                fact("part-b", self.second, "40"),
            ),
        )
        check = result.networks[0].checks[0]
        self.assertEqual(check.status, "consistent")
        self.assertEqual(check.expected_value, Decimal("100"))
        self.assertEqual(check.reported_value, Decimal("100"))
        self.assertEqual(check.difference, Decimal("0"))
        self.assertEqual(check.tolerance, Decimal("1.5"))

    def test_inconsistent_total_is_reported_beyond_rounding_intervals(self):
        result = check_calculation_relationships(
            self.relationships,
            (
                fact("total", self.parent, "100"),
                fact("part-a", self.first, "60"),
                fact("part-b", self.second, "30"),
            ),
        )
        check = result.networks[0].checks[0]
        self.assertEqual(check.status, "inconsistent")
        self.assertEqual(check.expected_value, Decimal("90"))
        self.assertEqual(check.difference, Decimal("10"))

    def test_negative_weights_are_applied(self):
        relationships = (
            arc(self.parent, self.first, "1"),
            arc(self.parent, self.second, "-1"),
        )
        result = check_calculation_relationships(
            relationships,
            (
                fact("total", self.parent, "40"),
                fact("part-a", self.first, "100"),
                fact("part-b", self.second, "60"),
            ),
        )
        self.assertEqual(result.networks[0].checks[0].status, "consistent")
        self.assertEqual(
            result.networks[0].checks[0].expected_value, Decimal("40")
        )

    def test_missing_and_conflicting_duplicate_children_are_not_guessed(self):
        missing = check_calculation_relationships(
            self.relationships,
            (
                fact("total", self.parent, "100"),
                fact("part-a", self.first, "60"),
            ),
        )
        self.assertEqual(
            missing.networks[0].checks[0].status, "missing_child_facts"
        )
        duplicate = check_calculation_relationships(
            self.relationships,
            (
                fact("total", self.parent, "100"),
                fact("part-a-1", self.first, "60"),
                fact("part-a-2", self.first, "60"),
                fact("part-b", self.second, "40"),
            ),
        )
        self.assertEqual(
            duplicate.networks[0].checks[0].status, "ambiguous_child_facts"
        )

    def test_context_and_unit_must_match_exactly(self):
        other_context = (*CONTEXT[:-1], (("axis", "explicit", "member", ""),))
        missing_context = check_calculation_relationships(
            self.relationships,
            (
                fact("total", self.parent, "100"),
                fact("part-a", self.first, "60", context=other_context),
                fact("part-b", self.second, "40"),
            ),
        )
        self.assertEqual(
            missing_context.networks[0].checks[0].status,
            "missing_child_facts",
        )
        wrong_unit = check_calculation_relationships(
            self.relationships,
            (
                fact("total", self.parent, "100"),
                fact("part-a", self.first, "60", unit=("measure", ("shares",))),
                fact("part-b", self.second, "40"),
            ),
        )
        self.assertEqual(
            wrong_unit.networks[0].checks[0].status,
            "incompatible_child_units",
        )

    def test_unknown_decimals_produces_indeterminate_accuracy(self):
        result = check_calculation_relationships(
            self.relationships,
            (
                fact("total", self.parent, "100", decimals=None),
                fact("part-a", self.first, "60"),
                fact("part-b", self.second, "40"),
            ),
        )
        self.assertEqual(
            result.networks[0].checks[0].status, "indeterminate_accuracy"
        )

    def test_precision_accuracy_is_used_when_decimals_is_absent(self):
        result = check_calculation_relationships(
            self.relationships,
            (
                fact(
                    "total",
                    self.parent,
                    "100",
                    decimals=None,
                    context=CONTEXT,
                    unit=UNIT,
                ),
                fact(
                    "part-a",
                    self.first,
                    "60",
                    decimals=None,
                    context=CONTEXT,
                    unit=UNIT,
                ),
                fact(
                    "part-b",
                    self.second,
                    "40",
                    decimals=None,
                    context=CONTEXT,
                    unit=UNIT,
                ),
            ),
        )
        self.assertEqual(
            result.networks[0].checks[0].status,
            "indeterminate_accuracy",
        )
        precise = tuple(
            CalculationFactRecord(
                item.fact_key,
                item.concept_qname,
                item.context_signature,
                item.unit_signature,
                item.value,
                None,
                "3",
                item.is_nil,
                item.source_reference,
            )
            for item in (
                fact("total", self.parent, "100", decimals=None),
                fact("part-a", self.first, "60", decimals=None),
                fact("part-b", self.second, "40", decimals=None),
            )
        )
        result = check_calculation_relationships(self.relationships, precise)
        self.assertEqual(result.networks[0].checks[0].status, "consistent")

    def test_nil_children_and_incompatible_units_have_distinct_statuses(self):
        nil = check_calculation_relationships(
            self.relationships,
            (
                fact("total", self.parent, "100"),
                fact("part-a", self.first, None, is_nil=True),
                fact("part-b", self.second, "40"),
            ),
        )
        self.assertEqual(nil.networks[0].checks[0].status, "nil_child_facts")
        incompatible = check_calculation_relationships(
            self.relationships,
            (
                fact("total", self.parent, "100"),
                fact("part-a", self.first, "60", unit=("measure", ("shares",))),
                fact("part-b", self.second, "40"),
            ),
        )
        self.assertEqual(
            incompatible.networks[0].checks[0].status,
            "incompatible_child_units",
        )

    def test_native_and_inline_adapters_build_context_and_unit_signatures(self):
        dimension = SimpleNamespace(
            axis_expanded="{urn:example}ProductAxis",
            member_expanded="{urn:example}Widget",
            kind="explicit",
            location="segment",
            member_xml=None,
        )
        context = SimpleNamespace(
            id="ctx",
            entity_scheme="urn:entity",
            entity_identifier="123",
            period_start="2024-01-01",
            period_end="2024-12-31",
            period_instant=None,
            period_forever=False,
            dimensions=(dimension,),
        )
        unit = SimpleNamespace(
            id="usd",
            measures_expanded=("{urn:iso}USD",),
            numerator_expanded=(),
            denominator_expanded=(),
        )
        source_fact = SimpleNamespace(
            id="fact-1",
            fact_key="fact:1",
            name="{urn:example}Revenue",
            concept_qname="{urn:example}Revenue",
            context_ref="ctx",
            unit_ref="usd",
            decimal_value=Decimal("10"),
            decimals="0",
            precision=None,
            is_nil=False,
        )
        inline = SimpleNamespace(
            contexts=(context,), units=(unit,), facts=(source_fact,)
        )
        native = SimpleNamespace(
            contexts=(context,), units=(unit,), facts=(source_fact,)
        )
        inline_records = calculation_facts_from_inline(inline)
        native_records = calculation_facts_from_instance(native)
        self.assertEqual(
            inline_records[0].context_signature,
            CONTEXT[:0]
            + (
                "urn:entity",
                "123",
                "2024-01-01",
                "2024-12-31",
                None,
                False,
                (
                    (
                        "{urn:example}ProductAxis",
                        "explicit",
                        "{urn:example}Widget",
                        "segment",
                    ),
                ),
            ),
        )
        self.assertEqual(
            inline_records[0].unit_signature, ("measure", ("{urn:iso}USD",))
        )
        self.assertEqual(native_records[0], inline_records[0])

    def test_inline_and_native_check_helpers_use_effective_networks(self):
        relationship = self.relationships[0]
        effective = SimpleNamespace(
            network="calculation",
            relationships=(relationship,),
        )
        taxonomy = SimpleNamespace(
            relationships=self.relationships,
            relationship_networks=(effective,),
        )
        context = SimpleNamespace(
            id="ctx",
            entity_scheme=CONTEXT[0],
            entity_identifier=CONTEXT[1],
            period_start=CONTEXT[2],
            period_end=CONTEXT[3],
            period_instant=CONTEXT[4],
            period_forever=CONTEXT[5],
            dimensions=(),
        )
        unit = SimpleNamespace(
            id="usd",
            measures=("USD",),
            numerator=(),
            denominator=(),
        )
        parent = SimpleNamespace(
            id="parent",
            name=self.parent,
            concept_qname=self.parent,
            context_ref="ctx",
            unit_ref="usd",
            decimal_value=Decimal("10"),
            decimals="0",
            precision=None,
            is_nil=False,
        )
        child = SimpleNamespace(
            id="child",
            name=self.first,
            concept_qname=self.first,
            context_ref="ctx",
            unit_ref="usd",
            decimal_value=Decimal("10"),
            decimals="0",
            precision=None,
            is_nil=False,
        )
        inline_data = SimpleNamespace(
            contexts=(context,),
            units=(unit,),
            facts=(parent, child),
        )
        inline_result = check_inline_calculations(taxonomy, inline_data)
        self.assertEqual(len(inline_result.networks[0].checks), 1)
        self.assertEqual(
            inline_result.networks[0].checks[0].status,
            "consistent",
        )

        native_parent = SimpleNamespace(
            fact_key="native-parent",
            id="parent",
            concept_qname=self.parent,
            context_ref="ctx",
            unit_ref="usd",
            decimal_value=Decimal("10"),
            decimals="0",
            precision=None,
            is_nil=False,
        )
        native_child = SimpleNamespace(
            fact_key="native-child",
            id="child",
            concept_qname=self.first,
            context_ref="ctx",
            unit_ref="usd",
            decimal_value=Decimal("10"),
            decimals="0",
            precision=None,
            is_nil=False,
        )
        native_data = SimpleNamespace(
            contexts=(context,),
            units=(unit,),
            facts=(native_parent, native_child),
        )
        native_result = check_instance_calculations(taxonomy, native_data)
        self.assertEqual(
            native_result.networks[0].checks[0].status,
            "consistent",
        )

    def test_supports_current_xbrl_2023_calculation_arcrole(self):
        relationship = replace(
            self.relationships[0],
            arcrole="https://xbrl.org/2023/arcrole/summation-item",
        )
        result = check_calculation_relationships(
            (relationship,),
            (
                fact("total", self.parent, "60"),
                fact("part-a", self.first, "60"),
            ),
        )
        self.assertEqual(
            result.networks[0].checks[0].status,
            "consistent",
        )

    def test_unresolved_calculation_arc_is_indeterminate(self):
        unresolved = replace(self.relationships[0], to_qname=None)
        result = check_calculation_relationships(
            (unresolved,),
            (fact("total", self.parent, "0"),),
        )
        self.assertEqual(
            result.networks[0].checks[0].status,
            "indeterminate_relationships",
        )

    def test_no_calculation_network_returns_a_warning(self):
        result = check_calculation_relationships((), ())
        self.assertFalse(result.networks)
        self.assertTrue(
            any("No summation-item" in item for item in result.warnings)
        )


if __name__ == "__main__":
    unittest.main()
