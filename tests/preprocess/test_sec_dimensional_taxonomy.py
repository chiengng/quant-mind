"""Tests for structural dimensional-fact to DTS assessment."""

import unittest

from quantmind.preprocess.sec_dimensional_facts import (
    SecDimensionalFactInventory,
    SecDimensionalFactObservation,
    SecDimensionalMember,
)
from quantmind.preprocess.sec_dimensional_taxonomy import (
    assess_dimensional_facts_against_taxonomy,
)
from quantmind.preprocess.sec_taxonomy import (
    TaxonomyData,
    TaxonomyDimension,
    TaxonomyDimensionalRelationshipSet,
    TaxonomyDimensionMember,
)


def inventory(
    kind="explicit",
    axis="issuer:RegionAxis",
    axis_expanded="{https://example.com/issuer}RegionAxis",
    member="issuer:EuropeMember",
    member_expanded="{https://example.com/issuer}EuropeMember",
):
    return SecDimensionalFactInventory(
        observations=(
            SecDimensionalFactObservation(
                concept="{https://example.com/issuer}Revenue",
                context_ref="ctx-1",
                unit_ref="USD",
                raw_value="100",
                value=None,
                decimals="0",
                precision=None,
                is_nil=False,
                hidden=False,
                period_start="2026-01-01",
                period_end="2026-03-31",
                period_instant=None,
                period_forever=False,
                dimensions=(
                    SecDimensionalMember(
                        axis=axis,
                        member=member,
                        kind=kind,
                        location="segment",
                        axis_expanded=axis_expanded,
                        member_expanded=member_expanded,
                    ),
                ),
            ),
        ),
        dimension_axes=(axis,),
        warnings=(),
    )


def taxonomy(*, complete=True, member_usable=True, typed=False):
    dimension = TaxonomyDimension(
        qname="{https://example.com/issuer}RegionAxis",
        dimension_type="typed" if typed else "explicit",
        domain_qname=None
        if typed
        else "{https://example.com/issuer}RegionDomain",
        default_member_qname=None,
        members=()
        if typed
        else (
            TaxonomyDimensionMember(
                "{https://example.com/issuer}EuropeMember",
                member_usable,
                "1",
                "https://example.com/role/segments",
            ),
        ),
        complete=complete,
        warnings=() if complete else ("member tree incomplete",),
        typed_domain_ref="issuer:RegionType" if typed else None,
    )
    relationship_set = TaxonomyDimensionalRelationshipSet(
        primary_item_qname="{https://example.com/issuer}Revenue",
        hypercube_qname="{https://example.com/issuer}RevenueCube",
        link_role="https://example.com/role/segments",
        arcrole="http://xbrl.org/int/dim/arcrole/all",
        closed=True,
        context_element="segment",
        dimensions=(dimension,),
        complete=complete,
        warnings=(),
    )
    return TaxonomyData(
        schema_urls=(),
        concepts=(),
        relationships=(),
        labels=(),
        warnings=(),
        dimensional_relationship_sets=(relationship_set,),
    )


class SecDimensionalTaxonomyAssessmentTests(unittest.TestCase):
    def test_exact_axis_and_member_match_preserves_scope(self):
        result = assess_dimensional_facts_against_taxonomy(
            inventory(), taxonomy()
        )
        assessment = result.assessments[0]
        self.assertEqual(assessment.status, "explicit_member_found")
        self.assertEqual(assessment.context_ref, "ctx-1")
        self.assertEqual(assessment.period_end, "2026-03-31")
        self.assertFalse(assessment.period_forever)
        self.assertEqual(
            assessment.matches[0].primary_item_qname,
            "{https://example.com/issuer}Revenue",
        )

    def test_missing_member_in_complete_tree_is_reported_as_not_found(self):
        result = assess_dimensional_facts_against_taxonomy(
            inventory(
                member="issuer:AsiaMember",
                member_expanded="{https://example.com/issuer}AsiaMember",
            ),
            taxonomy(),
        )
        self.assertEqual(result.assessments[0].status, "member_not_found")

    def test_missing_member_in_incomplete_tree_remains_unresolved(self):
        result = assess_dimensional_facts_against_taxonomy(
            inventory(
                member="issuer:AsiaMember",
                member_expanded="{https://example.com/issuer}AsiaMember",
            ),
            taxonomy(complete=False),
        )
        self.assertEqual(
            result.assessments[0].status, "member_not_found_unresolved"
        )
        self.assertTrue(
            any(
                "incomplete" in warning
                for warning in result.assessments[0].warnings
            )
        )

    def test_unusable_member_is_not_treated_as_reportable(self):
        result = assess_dimensional_facts_against_taxonomy(
            inventory(), taxonomy(member_usable=False)
        )
        self.assertEqual(result.assessments[0].status, "member_found_unusable")
        self.assertFalse(result.assessments[0].matches[0].member_usable)

    def test_typed_dimension_is_matched_without_interpreting_value(self):
        result = assess_dimensional_facts_against_taxonomy(
            inventory(kind="typed"), taxonomy(typed=True)
        )
        self.assertEqual(result.assessments[0].status, "typed_axis_found")
        self.assertEqual(
            result.assessments[0].matches[0].typed_domain_ref,
            "issuer:RegionType",
        )

    def test_unmatched_axis_is_not_inferred_from_its_label(self):
        result = assess_dimensional_facts_against_taxonomy(
            inventory(
                axis="issuer:ProductAxis",
                axis_expanded="{https://example.com/issuer}ProductAxis",
            ),
            taxonomy(),
        )
        self.assertEqual(result.assessments[0].status, "axis_not_found")


if __name__ == "__main__":
    unittest.main()
