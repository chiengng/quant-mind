"""Tests for Greenwald evidence period and contradiction comparisons."""

import unittest
from datetime import date
from decimal import Decimal
from typing import Literal

from pydantic import ValidationError

from quantmind.knowledge.greenwald_evidence_comparison import (
    GreenwaldEvidenceObservation,
    compare_greenwald_evidence,
)


def _observation(
    evidence_id: str,
    value: str,
    start: date | None,
    end: date | None,
    *,
    period_kind: Literal["instant", "duration", "forever"] = "duration",
    metric_name: str = "Operating income",
    unit: str = "USD millions",
    dimensions: tuple[tuple[str, str, str], ...] = (),
    source_family: str = "sec_companyfacts",
):
    return GreenwaldEvidenceObservation(
        evidence_id=evidence_id,
        metric_name=metric_name,
        value=Decimal(value),
        unit=unit,
        period_kind=period_kind,
        period_start=start,
        period_end=end,
        source_family=source_family,
        dimensions=dimensions,
    )


class GreenwaldEvidenceComparisonTests(unittest.TestCase):
    def test_same_period_different_values_are_conflicts(self):
        results = compare_greenwald_evidence(
            [
                _observation(
                    "fact:1",
                    "100",
                    date(2025, 1, 1),
                    date(2025, 12, 31),
                ),
                _observation(
                    "filing:1",
                    "95",
                    date(2025, 1, 1),
                    date(2025, 12, 31),
                ),
            ]
        )
        self.assertEqual(len(results), 1)
        self.assertEqual(results[0].status, "conflict")
        self.assertEqual(results[0].value_delta, Decimal("-5"))
        self.assertEqual(results[0].percentage_change, Decimal("-5"))

    def test_same_period_equal_values_are_consistent(self):
        results = compare_greenwald_evidence(
            [
                _observation(
                    "fact:1",
                    "100",
                    date(2025, 1, 1),
                    date(2025, 12, 31),
                ),
                _observation(
                    "filing:1",
                    "100",
                    date(2025, 1, 1),
                    date(2025, 12, 31),
                ),
            ]
        )
        self.assertEqual(results[0].status, "consistent")
        self.assertEqual(results[0].value_delta, Decimal("0"))

    def test_different_non_overlapping_periods_are_not_conflicts(self):
        results = compare_greenwald_evidence(
            [
                _observation(
                    "fy24",
                    "80",
                    date(2024, 1, 1),
                    date(2024, 12, 31),
                ),
                _observation(
                    "fy25",
                    "100",
                    date(2025, 1, 1),
                    date(2025, 12, 31),
                ),
            ]
        )
        self.assertEqual(results[0].status, "period_change")
        self.assertEqual(results[0].value_delta, Decimal("20"))
        self.assertEqual(results[0].percentage_change, Decimal("25"))

    def test_overlapping_duration_periods_are_not_comparable(self):
        results = compare_greenwald_evidence(
            [
                _observation(
                    "fy25",
                    "100",
                    date(2025, 1, 1),
                    date(2025, 12, 31),
                ),
                _observation(
                    "nine-months",
                    "75",
                    date(2025, 1, 1),
                    date(2025, 9, 30),
                ),
            ]
        )
        self.assertEqual(results[0].status, "not_comparable")
        self.assertIsNone(results[0].value_delta)

    def test_instant_and_duration_periods_are_not_comparable(self):
        results = compare_greenwald_evidence(
            [
                _observation(
                    "balance",
                    "100",
                    date(2025, 12, 31),
                    date(2025, 12, 31),
                    period_kind="instant",
                ),
                _observation(
                    "flow",
                    "100",
                    date(2025, 1, 1),
                    date(2025, 12, 31),
                ),
            ]
        )
        self.assertEqual(results[0].status, "not_comparable")

    def test_different_metrics_and_units_are_not_compared(self):
        results = compare_greenwald_evidence(
            [
                _observation(
                    "usd",
                    "100",
                    date(2025, 1, 1),
                    date(2025, 12, 31),
                ),
                _observation(
                    "shares",
                    "100",
                    date(2025, 1, 1),
                    date(2025, 12, 31),
                    unit="shares",
                ),
                _observation(
                    "revenue",
                    "100",
                    date(2025, 1, 1),
                    date(2025, 12, 31),
                    metric_name="Revenue",
                ),
            ]
        )
        self.assertEqual(results, [])

    def test_different_dimensions_are_not_compared(self):
        results = compare_greenwald_evidence(
            [
                _observation(
                    "consolidated",
                    "100",
                    date(2025, 1, 1),
                    date(2025, 12, 31),
                ),
                _observation(
                    "segment",
                    "40",
                    date(2025, 1, 1),
                    date(2025, 12, 31),
                    dimensions=(
                        (
                            "us-gaap:StatementBusinessSegmentsAxis",
                            "us-gaap:NorthAmericaMember",
                            "North America",
                        ),
                    ),
                ),
            ]
        )
        self.assertEqual(results, [])

    def test_dimension_order_does_not_change_comparison_context(self):
        north_america = (
            (
                "us-gaap:StatementBusinessSegmentsAxis",
                "us-gaap:NorthAmericaMember",
                "North America",
            ),
            (
                "us-gaap:ProductOrServiceAxis",
                "us-gaap:BeveragesMember",
                "Beverages",
            ),
        )
        results = compare_greenwald_evidence(
            [
                _observation(
                    "segment:1",
                    "40",
                    date(2025, 1, 1),
                    date(2025, 12, 31),
                    dimensions=north_america,
                ),
                _observation(
                    "segment:2",
                    "35",
                    date(2025, 1, 1),
                    date(2025, 12, 31),
                    dimensions=tuple(reversed(north_america)),
                ),
            ]
        )
        self.assertEqual(len(results), 1)
        self.assertEqual(results[0].status, "conflict")
        self.assertEqual(results[0].dimensions, tuple(sorted(north_america)))

    def test_dimension_label_changes_do_not_change_context_identity(self):
        results = compare_greenwald_evidence(
            [
                _observation(
                    "label-v1",
                    "40",
                    date(2025, 1, 1),
                    date(2025, 12, 31),
                    dimensions=(
                        (
                            "us-gaap:StatementBusinessSegmentsAxis",
                            "us-gaap:NorthAmericaMember",
                            "North America",
                        ),
                    ),
                ),
                _observation(
                    "label-v2",
                    "40",
                    date(2025, 1, 1),
                    date(2025, 12, 31),
                    dimensions=(
                        (
                            "us-gaap:StatementBusinessSegmentsAxis",
                            "us-gaap:NorthAmericaMember",
                            "North American operations",
                        ),
                    ),
                ),
            ]
        )
        self.assertEqual(len(results), 1)
        self.assertEqual(results[0].status, "consistent")
        self.assertEqual(
            results[0].dimensions[0][1], "us-gaap:NorthAmericaMember"
        )

    def test_observation_identity_fields_reject_whitespace(self):
        for field_name in (
            "evidence_id",
            "metric_name",
            "unit",
            "source_family",
        ):
            with (
                self.subTest(field=field_name),
                self.assertRaisesRegex(
                    ValidationError, f"{field_name} must not be blank"
                ),
            ):
                _observation(
                    "fact:1" if field_name != "evidence_id" else "  ",
                    "100",
                    date(2025, 1, 1),
                    date(2025, 12, 31),
                    **(
                        {field_name: "  "}
                        if field_name != "evidence_id"
                        else {}
                    ),
                )

    def test_blank_accession_is_rejected_when_supplied(self):
        with self.assertRaisesRegex(
            ValidationError, "accession must not be blank"
        ):
            GreenwaldEvidenceObservation(
                evidence_id="fact:1",
                metric_name="Operating income",
                value=Decimal("100"),
                unit="USD millions",
                period_kind="duration",
                period_start=date(2025, 1, 1),
                period_end=date(2025, 12, 31),
                source_family="sec_companyfacts",
                accession="  ",
            )

    def test_observations_reject_non_finite_values(self):
        for value in ("NaN", "Infinity", "-Infinity"):
            with self.subTest(value=value):
                with self.assertRaisesRegex(
                    ValidationError, "value must be finite"
                ):
                    _observation(
                        "non-finite",
                        value,
                        date(2025, 1, 1),
                        date(2025, 12, 31),
                    )

    def test_comparisons_reject_non_finite_change_values(self):
        base = {
            "comparison_id": "left::right",
            "metric_name": "Operating income",
            "unit": "USD millions",
            "left_evidence_id": "left",
            "right_evidence_id": "right",
            "status": "conflict",
            "explanation": "Conflicting reported values.",
        }
        for field_name in ("value_delta", "percentage_change"):
            with self.subTest(field_name=field_name):
                with self.assertRaisesRegex(
                    ValidationError, f"{field_name} must be finite"
                ):
                    GreenwaldEvidenceComparison(
                        **base, **{field_name: Decimal("NaN")}
                    )

    def test_observations_require_valid_periods(self):
        with self.assertRaises(ValidationError):
            _observation(
                "invalid",
                "100",
                date(2025, 1, 1),
                date(2025, 12, 31),
                period_kind="instant",
            )

    def test_expanded_dimension_identity_matches_different_prefixes(self):
        identity = (
            (
                "{http://fasb.org/us-gaap/2026}SegmentsAxis",
                "{https://example.com/issuer}NorthMember",
            ),
        )
        left = _observation(
            "prefix-a",
            "100",
            date(2025, 1, 1),
            date(2025, 12, 31),
            dimensions=(
                ("us-gaap:SegmentsAxis", "issuer:NorthMember", "North"),
            ),
        ).model_copy(update={"dimension_identity": identity})
        right = _observation(
            "prefix-b",
            "95",
            date(2025, 1, 1),
            date(2025, 12, 31),
            dimensions=(("gaap:SegmentsAxis", "ex:NorthMember", "Northern"),),
        ).model_copy(update={"dimension_identity": identity})
        results = compare_greenwald_evidence([left, right])
        self.assertEqual(len(results), 1)
        self.assertEqual(results[0].status, "conflict")
        self.assertEqual(results[0].dimensions[0][0], "us-gaap:SegmentsAxis")

    def test_lexical_and_expanded_dimension_identity_are_not_mixed(self):
        identity = (
            (
                "{http://fasb.org/us-gaap/2026}SegmentsAxis",
                "{https://example.com/issuer}NorthMember",
            ),
        )
        lexical = _observation(
            "lexical",
            "100",
            date(2025, 1, 1),
            date(2025, 12, 31),
            dimensions=(
                ("us-gaap:SegmentsAxis", "issuer:NorthMember", "North"),
            ),
        )
        expanded = _observation(
            "expanded",
            "95",
            date(2025, 1, 1),
            date(2025, 12, 31),
            dimensions=(("gaap:SegmentsAxis", "ex:NorthMember", "North"),),
        ).model_copy(update={"dimension_identity": identity})
        self.assertEqual(compare_greenwald_evidence([lexical, expanded]), [])

    def test_dimension_identity_must_align_with_dimensions(self):
        with self.assertRaisesRegex(ValidationError, "must align"):
            GreenwaldEvidenceObservation(
                evidence_id="bad-identity",
                metric_name="Revenue",
                value=Decimal("100"),
                unit="USD",
                period_kind="duration",
                period_start=date(2025, 1, 1),
                period_end=date(2025, 12, 31),
                source_family="sec_inline_xbrl",
                dimensions=(("axis", "member", "label"),),
                dimension_identity=(),
            )

    def test_duplicate_dimension_axes_are_rejected(self):
        with self.assertRaisesRegex(ValidationError, "one member per axis"):
            _observation(
                "duplicate-axis",
                "100",
                date(2025, 1, 1),
                date(2025, 12, 31),
                dimensions=(
                    ("us-gaap:ProductAxis", "us-gaap:WaterMember", "Water"),
                    ("us-gaap:ProductAxis", "us-gaap:CoffeeMember", "Coffee"),
                ),
            )

    def test_blank_dimension_axis_or_member_is_rejected(self):
        with self.assertRaisesRegex(ValidationError, "must not be blank"):
            _observation(
                "blank-axis",
                "100",
                date(2025, 1, 1),
                date(2025, 12, 31),
                dimensions=((" ", "us-gaap:WaterMember", "Water"),),
            )

    def test_forever_period_equal_values_are_consistent(self):
        results = compare_greenwald_evidence(
            [
                _observation(
                    "forever:1", "100", None, None, period_kind="forever"
                ),
                _observation(
                    "forever:2", "100", None, None, period_kind="forever"
                ),
            ]
        )
        self.assertEqual(len(results), 1)
        self.assertEqual(results[0].status, "consistent")
        self.assertEqual(results[0].value_delta, Decimal("0"))

    def test_forever_period_different_values_are_conflicts(self):
        results = compare_greenwald_evidence(
            [
                _observation(
                    "forever:1", "100", None, None, period_kind="forever"
                ),
                _observation(
                    "forever:2", "95", None, None, period_kind="forever"
                ),
            ]
        )
        self.assertEqual(results[0].status, "conflict")
        self.assertEqual(results[0].value_delta, Decimal("-5"))

    def test_forever_and_dated_periods_are_not_comparable(self):
        results = compare_greenwald_evidence(
            [
                _observation(
                    "forever", "100", None, None, period_kind="forever"
                ),
                _observation(
                    "annual", "100", date(2025, 1, 1), date(2025, 12, 31)
                ),
            ]
        )
        self.assertEqual(results[0].status, "not_comparable")
        self.assertIsNone(results[0].value_delta)

    def test_forever_period_rejects_dated_boundaries(self):
        with self.assertRaisesRegex(ValidationError, "must not have"):
            _observation(
                "forever-invalid",
                "100",
                date(2025, 1, 1),
                date(2025, 12, 31),
                period_kind="forever",
            )

    def test_dated_periods_reject_missing_boundaries(self):
        with self.assertRaisesRegex(ValidationError, "require start and end"):
            _observation("duration-invalid", "100", None, None)

    def test_duplicate_evidence_ids_are_rejected(self):
        observation = _observation(
            "same",
            "100",
            date(2025, 1, 1),
            date(2025, 12, 31),
        )
        with self.assertRaisesRegex(ValueError, "must be unique"):
            compare_greenwald_evidence([observation, observation])


if __name__ == "__main__":
    unittest.main()
