"""Tests for exact-context reported gross and operating margins."""

from datetime import date
from decimal import Decimal

from quantmind.preprocess.sec_edgar import SecFact
from quantmind.preprocess.sec_greenwald_margins import (
    build_sec_greenwald_margin_review,
)
from quantmind.preprocess.sec_greenwald_metric_candidates import (
    MetricMappingStatus,
    SecGreenwaldMetricCandidate,
    SecGreenwaldMetricCandidateReview,
)


def candidate(
    metric: str,
    tag: str,
    value: str,
    *,
    accession: str = "0000001234-26-000001",
    start: date = date(2025, 1, 1),
    end: date = date(2025, 12, 31),
    unit: str = "USD",
    status: MetricMappingStatus = "mapped",
) -> SecGreenwaldMetricCandidate:
    fact = SecFact(
        cik="0000001234",
        taxonomy="us-gaap",
        tag=tag,
        label=tag,
        value=Decimal(value),
        unit=unit,
        start=start,
        end=end,
        accession_number=accession,
        form="10-K",
        filed=date(2026, 2, 15),
        fiscal_year=2025,
        fiscal_period="FY",
        frame="CY2025",
    )
    return SecGreenwaldMetricCandidate(
        fact=fact,
        metric=metric,
        status=status,
        mapping=None,
        taxonomy_concept_qnames=(),
        taxonomy_source_urls=(),
        company_facts_source=None,
        warnings=(),
    )


def review(*items: SecGreenwaldMetricCandidate):
    return SecGreenwaldMetricCandidateReview(
        candidates=items,
        unmapped_facts=(),
        warnings=(),
    )


def test_computes_gross_and_operating_margins_on_exact_context():
    result = build_sec_greenwald_margin_review(
        review(
            candidate("revenue", "Revenues", "1000"),
            candidate("gross_profit", "GrossProfit", "400"),
            candidate("operating_income", "OperatingIncomeLoss", "150"),
        )
    )

    assert [item.metric for item in result.contexts] == [
        "gross_profit_margin",
        "operating_margin",
    ]
    assert result.contexts[0].observations[0].margin == Decimal("0.4")
    assert result.contexts[1].observations[0].margin == Decimal("0.15")


def test_does_not_pair_different_accessions_or_units():
    result = build_sec_greenwald_margin_review(
        review(
            candidate("revenue", "Revenues", "1000"),
            candidate(
                "gross_profit",
                "GrossProfit",
                "400",
                accession="0000001234-26-000002",
            ),
            candidate(
                "operating_income",
                "OperatingIncomeLoss",
                "150",
                unit="EUR",
            ),
        )
    )

    assert result.contexts == ()
    assert result.unmatched_candidate_indices == (1, 2)
    assert any("no exact-context" in item for item in result.warnings)


def test_preserves_conflicting_candidates_and_provisional_mappings():
    result = build_sec_greenwald_margin_review(
        review(
            candidate("revenue", "Revenues", "1000"),
            candidate("gross_profit", "GrossProfit", "400"),
            candidate(
                "gross_profit",
                "GrossProfit",
                "450",
                status="taxonomy_not_supplied",
            ),
        )
    )

    context = result.contexts[0]
    assert context.status == "conflict"
    assert {item.margin for item in context.observations} == {
        Decimal("0.4"),
        Decimal("0.45"),
    }
    assert any("none was selected" in item for item in result.warnings)
    assert any("provisional" in item for item in result.warnings)


def test_non_positive_revenue_omits_margin_and_missing_review_is_unknown():
    result = build_sec_greenwald_margin_review(
        review(
            candidate("revenue", "Revenues", "0"),
            candidate("gross_profit", "GrossProfit", "10"),
        )
    )
    observation = result.contexts[0].observations[0]
    assert observation.margin is None
    assert observation.status == "non_positive_revenue"
    assert result.contexts[0].status == "non_positive_revenue"

    missing = build_sec_greenwald_margin_review(None)
    assert missing.contexts == ()
    assert any("unknown, not zero" in item for item in missing.warnings)
