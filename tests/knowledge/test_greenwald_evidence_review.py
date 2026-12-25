"""Tests for attaching evidence comparisons to Greenwald normalization."""

import unittest
from datetime import date, datetime, timezone
from decimal import Decimal

from quantmind.knowledge._base import SourceRef
from quantmind.knowledge.greenwald import (
    GreenwaldAccountingNormalization,
    GreenwaldEvidenceReference,
    GreenwaldNormalizedMetric,
)
from quantmind.knowledge.greenwald_evidence_comparison import (
    GreenwaldEvidenceObservation,
)
from quantmind.knowledge.greenwald_evidence_review import (
    build_greenwald_evidence_review,
)


def _normalization():
    as_of = datetime(2026, 12, 20, tzinfo=timezone.utc)
    source = SourceRef(kind="manual", uri="research://evidence-review")
    return GreenwaldAccountingNormalization(
        as_of=as_of,
        source=source,
        company="Example Co",
        evidence=[
            GreenwaldEvidenceReference(
                evidence_id="fact:fy25",
                relationship="supports",
                interpretation="Company Facts annual observation.",
            ),
            GreenwaldEvidenceReference(
                evidence_id="filing:fy25",
                relationship="context",
                interpretation="Filed annual statement observation.",
            ),
            GreenwaldEvidenceReference(
                evidence_id="fact:fy24",
                relationship="supports",
                interpretation="Prior-year annual observation.",
            ),
        ],
        metrics=[
            GreenwaldNormalizedMetric(
                name="Operating earnings",
                reported_value=Decimal("100"),
                unit="USD millions",
                period="FY2025",
                evidence_ids=["fact:fy25"],
                selection_rationale="Selected the filed annual metric.",
            )
        ],
        unresolved_comparison_ids=["comparison:previous-review"],
    )


def _observation(evidence_id, value, year):
    return GreenwaldEvidenceObservation(
        evidence_id=evidence_id,
        metric_name="Operating income",
        value=Decimal(value),
        unit="USD millions",
        period_kind="duration",
        period_start=date(year, 1, 1),
        period_end=date(year, 12, 31),
        source_family="sec_companyfacts",
    )


class GreenwaldEvidenceReviewTests(unittest.TestCase):
    def test_conflicts_are_attached_to_normalization_as_unresolved(self):
        review = build_greenwald_evidence_review(
            _normalization(),
            [
                _observation("fact:fy25", "100", 2025),
                _observation("filing:fy25", "95", 2025),
            ],
        )
        self.assertEqual(review.comparisons[0].status, "conflict")
        self.assertEqual(
            review.unresolved_comparison_ids,
            [
                "comparison:previous-review",
                "fact:fy25::filing:fy25",
            ],
        )
        self.assertEqual(
            review.normalization.unresolved_comparison_ids,
            review.unresolved_comparison_ids,
        )

    def test_period_changes_are_retained_without_becoming_conflicts(self):
        review = build_greenwald_evidence_review(
            _normalization(),
            [
                _observation("fact:fy24", "80", 2024),
                _observation("fact:fy25", "100", 2025),
            ],
        )
        self.assertEqual(review.comparisons[0].status, "period_change")
        self.assertEqual(
            review.unresolved_comparison_ids,
            ["comparison:previous-review"],
        )

    def test_unattached_observations_are_rejected(self):
        with self.assertRaisesRegex(ValueError, "not attached"):
            build_greenwald_evidence_review(
                _normalization(),
                [
                    _observation("not-in-dossier", "100", 2025),
                ],
            )

    def test_deserialized_review_rejects_tampered_comparison(self):
        review = build_greenwald_evidence_review(
            _normalization(),
            [
                _observation("fact:fy25", "100", 2025),
                _observation("filing:fy25", "95", 2025),
            ],
        )
        payload = review.model_dump()
        payload["comparisons"][0]["status"] = "consistent"
        with self.assertRaisesRegex(
            ValueError, "comparisons must match the attached observations"
        ):
            type(review).model_validate(payload)

    def test_deserialized_review_rejects_omitted_comparison(self):
        review = build_greenwald_evidence_review(
            _normalization(),
            [
                _observation("fact:fy25", "100", 2025),
                _observation("filing:fy25", "95", 2025),
            ],
        )
        payload = review.model_dump()
        payload["comparisons"] = []
        with self.assertRaisesRegex(
            ValueError, "comparisons must match the attached observations"
        ):
            type(review).model_validate(payload)

    def test_deserialized_review_rejects_omitted_conflict_from_unresolved_ids(
        self,
    ):
        review = build_greenwald_evidence_review(
            _normalization(),
            [
                _observation("fact:fy25", "100", 2025),
                _observation("filing:fy25", "95", 2025),
            ],
        )
        payload = review.model_dump()
        payload["unresolved_comparison_ids"] = ["comparison:previous-review"]
        payload["normalization"]["unresolved_comparison_ids"] = [
            "comparison:previous-review"
        ]
        with self.assertRaisesRegex(
            ValueError, "must include every conflict or non-comparable"
        ):
            type(review).model_validate(payload)

    def test_review_round_trips(self):
        review = build_greenwald_evidence_review(
            _normalization(),
            [
                _observation("fact:fy25", "100", 2025),
                _observation("filing:fy25", "100", 2025),
            ],
        )
        restored = type(review).model_validate_json(review.model_dump_json())
        self.assertEqual(restored, review)


if __name__ == "__main__":
    unittest.main()
