"""Tests for conservative criterion-level Greenwald validation aggregation."""

import unittest
from datetime import datetime, timezone
from decimal import Decimal

from quantmind.knowledge.greenwald import (
    GreenwaldAccountingNormalization,
    GreenwaldEvidenceReference,
)
from quantmind.knowledge.greenwald_evidence_comparison import (
    GreenwaldEvidenceComparison,
)
from quantmind.knowledge.greenwald_validation import (
    build_greenwald_validation_report,
)
from quantmind.preprocess.sec_greenwald_readiness import (
    SecGreenwaldCriterionReadiness,
    SecGreenwaldReadinessReport,
)


def _readiness(*, evidence_count: int = 2, limitations: tuple[str, ...] = ()):
    criterion = SecGreenwaldCriterionReadiness(
        criterion="earnings_power",
        topics=("earnings_power",),
        status=(
            "no_indexed_evidence"
            if not evidence_count
            else "partial"
            if limitations
            else "evidence_available"
        ),
        evidence_count=evidence_count,
        candidate_count=0,
        required_sources=(),
        supporting_sources=(),
        limitations=limitations,
    )
    return SecGreenwaldReadinessReport(
        issuer_cik="0000000001",
        issuer_name="Example Co",
        criteria=(criterion,),
        coverage_snapshot_sha256=None,
        warnings=(),
    )


class GreenwaldValidationTests(unittest.TestCase):
    def _normalization(self):
        return GreenwaldAccountingNormalization(
            as_of=datetime(2026, 12, 24, tzinfo=timezone.utc),
            source={"kind": "manual", "uri": "research://validation"},
            company="Example Co",
            metrics=[
                {
                    "name": "Operating earnings",
                    "reported_value": Decimal("100"),
                    "unit": "USD millions",
                    "period": "FY2025",
                    "evidence_ids": ["sec:income"],
                    "selection_rationale": "Explicit analyst selection.",
                }
            ],
            evidence=[
                GreenwaldEvidenceReference(
                    evidence_id="sec:income",
                    relationship="supports",
                    interpretation="Reported operating income.",
                )
            ],
        )

    def test_available_sec_evidence_is_only_partially_supportive(self):
        report = build_greenwald_validation_report(
            _readiness(), normalization=self._normalization()
        )
        criterion = report.by_criterion("earnings_power")
        self.assertEqual(criterion.status, "partially_supported")
        self.assertIn("sec:income", criterion.evidence_ids)
        self.assertIn(
            "accounting_normalization", criterion.quantitative_artifacts
        )
        self.assertTrue(criterion.external_research_required)

    def test_missing_evidence_is_not_assessed_not_zero(self):
        report = build_greenwald_validation_report(_readiness(evidence_count=0))
        criterion = report.by_criterion("earnings_power")
        self.assertEqual(criterion.status, "not_assessed")
        self.assertEqual(criterion.evidence_ids, ())

    def test_readiness_limitations_prevent_overstatement(self):
        report = build_greenwald_validation_report(
            _readiness(limitations=("Annual filing archive incomplete.",)),
            normalization=self._normalization(),
        )
        self.assertEqual(
            report.by_criterion("earnings_power").status,
            "insufficient_evidence",
        )

    def test_conflict_linked_by_unresolved_id_is_explicit(self):
        normalization = self._normalization().model_copy(
            update={"unresolved_comparison_ids": ["sec:income::sec:amended"]}
        )
        comparison = GreenwaldEvidenceComparison(
            comparison_id="sec:income::sec:amended",
            metric_name="Operating income",
            unit="USD millions",
            left_evidence_id="sec:income",
            right_evidence_id="sec:amended",
            status="conflict",
            explanation="Same-period values differ.",
        )
        report = build_greenwald_validation_report(
            _readiness(), normalization=normalization, comparisons=[comparison]
        )
        criterion = report.by_criterion("earnings_power")
        self.assertEqual(criterion.status, "conflicted")
        self.assertEqual(
            criterion.unresolved_comparison_ids,
            ("sec:income::sec:amended",),
        )

    def test_duplicate_readiness_criteria_are_rejected(self):
        readiness = _readiness()
        duplicate = readiness.__class__(
            issuer_cik=readiness.issuer_cik,
            issuer_name=readiness.issuer_name,
            criteria=readiness.criteria + readiness.criteria,
            coverage_snapshot_sha256=readiness.coverage_snapshot_sha256,
            warnings=readiness.warnings,
        )
        with self.assertRaisesRegex(ValueError, "duplicate Greenwald criteria"):
            build_greenwald_validation_report(duplicate)

    def test_company_mismatch_is_rejected(self):
        normalization = self._normalization().model_copy(
            update={"company": "Different Co"}
        )
        with self.assertRaisesRegex(ValueError, "does not match"):
            build_greenwald_validation_report(
                _readiness(), normalization=normalization
            )


if __name__ == "__main__":
    unittest.main()
