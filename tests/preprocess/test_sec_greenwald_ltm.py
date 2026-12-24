"""Tests for rolling LTM candidate derivation."""

from datetime import date
from decimal import Decimal
from typing import Literal

from quantmind.preprocess.sec_discrete_quarters import (
    SecDiscreteQuarterCandidate,
    SecDiscreteQuarterReview,
)
from quantmind.preprocess.sec_edgar import SecFact
from quantmind.preprocess.sec_greenwald_ltm import (
    build_sec_greenwald_ltm_candidates,
)


def fact(
    *,
    start: date,
    end: date,
    value: str,
    accession: str,
    fiscal_period: str,
    form: str = "10-Q",
    filed: date = date(2026, 2, 15),
    unit: str = "USD",
) -> SecFact:
    return SecFact(
        cik="0000001234",
        taxonomy="us-gaap",
        tag="Revenues",
        label="Revenue",
        value=Decimal(value),
        unit=unit,
        start=start,
        end=end,
        accession_number=accession,
        form=form,
        filed=filed,
        fiscal_year=2025,
        fiscal_period=fiscal_period,
        frame=None,
    )


def q1_fact(*, unit: str = "USD") -> SecFact:
    return fact(
        start=date(2025, 1, 1),
        end=date(2025, 3, 31),
        value="10",
        accession="0000001234-25-000001",
        fiscal_period="Q1",
        filed=date(2025, 5, 1),
        unit=unit,
    )


def derived_quarter(
    quarter: str,
    *,
    value: str,
    current_accession: str,
    unit: str = "USD",
    status: Literal["candidate", "conflicting_candidates"] = "candidate",
) -> SecDiscreteQuarterCandidate:
    prior_end, period_end, current_ytd, prior_ytd, form = {
        "Q2": (
            date(2025, 3, 31),
            date(2025, 6, 30),
            "30",
            "10",
            "10-Q",
        ),
        "Q3": (
            date(2025, 6, 30),
            date(2025, 9, 30),
            "60",
            "30",
            "10-Q",
        ),
        "FY": (
            date(2025, 9, 30),
            date(2025, 12, 31),
            "100",
            "60",
            "10-K",
        ),
    }[quarter]
    prior_accession = f"0000001234-25-prior-{quarter}"
    current_fact = fact(
        start=date(2025, 1, 1),
        end=period_end,
        value=current_ytd,
        accession=current_accession,
        fiscal_period=quarter,
        form=form,
        filed=date(2026, 2, 15),
        unit=unit,
    )
    prior_period = {"Q2": "Q1", "Q3": "Q2", "FY": "Q3"}[quarter]
    prior_fact = fact(
        start=date(2025, 1, 1),
        end=prior_end,
        value=prior_ytd,
        accession=prior_accession,
        fiscal_period=prior_period,
        form="10-Q",
        filed=date(2025, 11, 1),
        unit=unit,
    )
    return SecDiscreteQuarterCandidate(
        cik="0000001234",
        taxonomy="us-gaap",
        tag="Revenues",
        unit=unit,
        fiscal_year=2025,
        fiscal_period=quarter,
        period_start=date(2025, 1, 1),
        period_end=period_end,
        prior_period_end=prior_end,
        current_ytd_value=Decimal(current_ytd),
        prior_ytd_value=Decimal(prior_ytd),
        discrete_value=Decimal(value),
        current_accession=current_accession,
        current_filed=date(2026, 2, 15),
        prior_accession=prior_accession,
        prior_filed=date(2025, 11, 1),
        status=status,
        current_fact=current_fact,
        prior_fact=prior_fact,
    )


def review(*candidates: SecDiscreteQuarterCandidate):
    return SecDiscreteQuarterReview(candidates=tuple(candidates), warnings=())


def test_builds_ltm_from_four_contiguous_quarters_and_preserves_sources():
    q2 = derived_quarter(
        "Q2", value="20", current_accession="0000001234-25-q2"
    )
    q3 = derived_quarter(
        "Q3", value="30", current_accession="0000001234-25-q3"
    )
    q4 = derived_quarter(
        "FY", value="40", current_accession="0000001234-25-fy"
    )

    result = build_sec_greenwald_ltm_candidates((q1_fact(),), review(q2, q3, q4))

    assert len(result.candidates) == 1
    candidate = result.candidates[0]
    assert candidate.value == Decimal("100")
    assert candidate.period_start == date(2025, 1, 1)
    assert candidate.period_end == date(2025, 12, 31)
    assert candidate.status == "candidate"
    assert candidate.accessions == tuple(
        sorted(
            (
                "0000001234-25-000001",
                "0000001234-25-q2",
                q2.prior_accession,
                "0000001234-25-q3",
                q3.prior_accession,
                "0000001234-25-fy",
                q4.prior_accession,
            )
        )
    )
    assert candidate.quarters[0].source_facts == (q1_fact(),)
    assert candidate.quarters[1].discrete_candidate is q2


def test_missing_q1_is_unknown_not_zero():
    q2 = derived_quarter(
        "Q2", value="20", current_accession="0000001234-25-q2"
    )
    result = build_sec_greenwald_ltm_candidates((), review(q2))

    assert result.candidates == ()
    assert any("No eligible reported Q1" in item for item in result.warnings)
    assert any("not evidence" in item for item in result.warnings)


def test_conflicting_quarter_versions_keep_all_ltm_combinations():
    q2a = derived_quarter(
        "Q2", value="20", current_accession="0000001234-25-q2a"
    )
    q2b = derived_quarter(
        "Q2",
        value="25",
        current_accession="0000001234-25-q2b",
        status="conflicting_candidates",
    )
    q3 = derived_quarter(
        "Q3", value="30", current_accession="0000001234-25-q3"
    )
    q4 = derived_quarter(
        "FY", value="40", current_accession="0000001234-25-fy"
    )

    result = build_sec_greenwald_ltm_candidates(
        (q1_fact(),), review(q2a, q2b, q3, q4)
    )

    assert len(result.candidates) == 2
    assert {item.value for item in result.candidates} == {
        Decimal("100"),
        Decimal("105"),
    }
    assert all(
        item.status == "conflicting_candidates" for item in result.candidates
    )
    assert any("no fact version" in item for item in result.warnings)


def test_different_units_do_not_combine():
    q2 = derived_quarter(
        "Q2",
        value="20",
        current_accession="0000001234-25-q2",
        unit="EUR",
    )
    q3 = derived_quarter(
        "Q3", value="30", current_accession="0000001234-25-q3"
    )
    q4 = derived_quarter(
        "FY", value="40", current_accession="0000001234-25-fy"
    )

    result = build_sec_greenwald_ltm_candidates(
        (q1_fact(unit="USD"),), review(q2, q3, q4)
    )

    assert result.candidates == ()
    assert any("No rolling LTM candidate" in item for item in result.warnings)


def test_gap_in_quarter_sequence_prevents_ltm():
    q2 = derived_quarter(
        "Q2", value="20", current_accession="0000001234-25-q2"
    )
    q4 = derived_quarter(
        "FY", value="40", current_accession="0000001234-25-fy"
    )

    result = build_sec_greenwald_ltm_candidates(
        (q1_fact(),), review(q2, q4)
    )

    assert result.candidates == ()
