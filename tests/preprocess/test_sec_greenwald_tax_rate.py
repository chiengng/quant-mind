"""Tests for filing-scoped reported tax-rate diagnostics."""

from datetime import date
from decimal import Decimal

from quantmind.preprocess.sec_edgar import SecFact, SecSource
from quantmind.preprocess.sec_greenwald_metric_candidates import (
    SecGreenwaldMetricCandidate,
    SecGreenwaldMetricCandidateReview,
)
from quantmind.preprocess.sec_greenwald_tax_rate import (
    build_sec_greenwald_tax_rate_review,
)


def candidate(
    metric: str,
    tag: str,
    value: str,
    *,
    accession: str | None = "0000001234-26-000001",
    start: date | None = date(2025, 1, 1),
    end: date = date(2025, 12, 31),
    unit: str = "USD",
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
        status="mapped",
        mapping=None,
        taxonomy_concept_qnames=(),
        taxonomy_source_urls=(),
        company_facts_source=SecSource(
            "https://data.sec.gov/api/xbrl/companyfacts/CIK0000001234.json",
            "a" * 64,
            "2026-12-24T12:00:00+00:00",
        ),
        warnings=(),
    )


def review(*items: SecGreenwaldMetricCandidate):
    return SecGreenwaldMetricCandidateReview(
        candidates=items,
        unmapped_facts=(),
        warnings=(),
    )


def test_pairs_tax_and_pretax_only_on_exact_accession_period_and_unit():
    result = build_sec_greenwald_tax_rate_review(
        review(
            candidate("income_tax_expense", "IncomeTaxExpenseBenefit", "200"),
            candidate(
                "pretax_income",
                "IncomeLossBeforeTax",
                "1000",
            ),
            candidate(
                "pretax_income",
                "IncomeLossBeforeTax",
                "900",
                accession="0000001234-26-000002",
            ),
        )
    )

    assert len(result.contexts) == 1
    context = result.contexts[0]
    assert context.status == "single_candidate"
    assert context.observations[0].observed_tax_rate == Decimal("0.2")
    assert result.unmatched_pretax_candidate_indices == (2,)
    assert any(
        "no exact-context counterpart" in item for item in result.warnings
    )


def test_preserves_tax_benefit_and_non_positive_pretax_without_normalizing():
    result = build_sec_greenwald_tax_rate_review(
        review(
            candidate("income_tax_expense", "IncomeTaxExpenseBenefit", "-50"),
            candidate("pretax_income", "IncomeLossBeforeTax", "1000"),
        )
    )
    observation = result.contexts[0].observations[0]
    assert observation.status == "tax_benefit"
    assert observation.observed_tax_rate == Decimal("-0.05")

    non_positive = build_sec_greenwald_tax_rate_review(
        review(
            candidate("income_tax_expense", "IncomeTaxExpenseBenefit", "10"),
            candidate("pretax_income", "IncomeLossBeforeTax", "0"),
        )
    )
    assert (
        non_positive.contexts[0].observations[0].status == "non_positive_pretax"
    )
    assert non_positive.contexts[0].observations[0].observed_tax_rate is None


def test_reports_conflicting_tax_rate_candidates_without_selecting_one():
    result = build_sec_greenwald_tax_rate_review(
        review(
            candidate("income_tax_expense", "IncomeTaxExpenseBenefit", "200"),
            candidate("income_tax_expense", "IncomeTaxExpenseBenefit", "250"),
            candidate("pretax_income", "IncomeLossBeforeTax", "1000"),
        )
    )
    context = result.contexts[0]
    assert context.status == "conflict"
    assert {item.observed_tax_rate for item in context.observations} == {
        Decimal("0.2"),
        Decimal("0.25"),
    }
    assert any("none was selected" in item for item in result.warnings)


def test_missing_metric_review_is_unknown_not_zero():
    result = build_sec_greenwald_tax_rate_review(None)
    assert result.contexts == ()
    assert any("unknown, not zero" in item for item in result.warnings)
