"""Tests for the unified SEC to Greenwald comparison adapter."""

from dataclasses import replace
from decimal import Decimal
from types import SimpleNamespace

from quantmind.flows.greenwald_sec_evidence_adapter import (
    adapt_sec_metric_candidates_for_greenwald_comparison,
)
from quantmind.knowledge.greenwald_evidence_comparison import (
    compare_greenwald_evidence,
)
from quantmind.preprocess.sec_greenwald_metric_candidates import (
    DEFAULT_METRIC_DEFINITIONS,
)
from quantmind.preprocess.sec_greenwald_metric_candidates_unified import (
    SecUnifiedGreenwaldMetricCandidate,
    SecUnifiedGreenwaldMetricCandidateReview,
)
from quantmind.preprocess.sec_unified_financial_evidence import (
    SecFinancialEvidence,
)


def _evidence(**changes):
    values = dict(
        evidence_id="inline_xbrl:acc:1",
        source_kind="inline_xbrl",
        issuer_cik="0000000123",
        issuer_name="Example Corp",
        accession_number="0000000123-26-000001",
        form="10-K",
        filing_date="2026-02-15",
        report_date="2025-12-31",
        fiscal_year=2025,
        fiscal_period="FY",
        source_filename="filing.htm",
        taxonomy=None,
        concept="{http://fasb.org/us-gaap/2026}Revenues",
        concept_label="Revenue",
        raw_value="125.50",
        unit="USD",
        period_start="2025-01-01",
        period_end="2025-12-31",
        period_instant=None,
        context_ref="ctx1",
        unit_ref="unit1",
        decimals="0",
        precision=None,
        dimension_segments=None,
        dimensions=(),
        source=None,
        source_record=SimpleNamespace(decimal_value=Decimal("125.50")),
        context=object(),
        unit_definition=object(),
        period_forever=None,
        dimension_identity=(),
    )
    values.update(changes)
    return SecFinancialEvidence(**values)


def _review(evidence, *, status="mapped", metric="revenue"):
    return SecUnifiedGreenwaldMetricCandidateReview(
        candidates=(
            SecUnifiedGreenwaldMetricCandidate(
                evidence=evidence,
                metric=metric,
                status=status,
                mapping=DEFAULT_METRIC_DEFINITIONS[0] if metric else None,
                taxonomy_concept_qnames=(),
                taxonomy_source_urls=(),
                warnings=(),
            ),
        ),
        warnings=(),
    )


def test_adapter_preserves_identity_period_source_and_exact_decimal():
    evidence = _evidence()
    result = adapt_sec_metric_candidates_for_greenwald_comparison(
        _review(evidence)
    )
    assert len(result.observations) == 1
    observation = result.observations[0]
    assert observation.evidence_id == evidence.evidence_id
    assert (
        observation.value.as_tuple()
        == __import__("decimal").Decimal("125.50").as_tuple()
    )
    assert observation.metric_name == "revenue"
    assert observation.unit == "USD"
    assert observation.period_kind == "duration"
    assert observation.period_start.isoformat() == "2025-01-01"
    assert observation.period_end.isoformat() == "2025-12-31"
    assert observation.source_family == "sec_inline_xbrl"
    assert observation.accession == evidence.accession_number
    assert result.exclusions == ()


def test_adapter_withholds_provisional_mapping_and_unresolved_context():
    provisional = _evidence(evidence_id="provisional")
    unresolved = _evidence(
        evidence_id="unresolved",
        context=None,
    )
    review = SecUnifiedGreenwaldMetricCandidateReview(
        candidates=(
            replace(
                _review(provisional).candidates[0],
                status="taxonomy_not_supplied",
            ),
            _review(unresolved).candidates[0],
        ),
        warnings=(),
    )
    result = adapt_sec_metric_candidates_for_greenwald_comparison(review)
    assert result.observations == ()
    assert {item.evidence_id for item in result.exclusions} == {
        "provisional",
        "unresolved",
    }


def test_adapter_does_not_infer_unit_or_accept_unparsed_dimensions():
    missing_unit = _evidence(evidence_id="missing-unit", unit=None)
    unparsed = _evidence(
        evidence_id="unparsed",
        dimension_segments="axis=member",
        dimensions=(),
    )
    review = SecUnifiedGreenwaldMetricCandidateReview(
        candidates=(
            _review(missing_unit).candidates[0],
            _review(unparsed).candidates[0],
        ),
        warnings=(),
    )
    result = adapt_sec_metric_candidates_for_greenwald_comparison(review)
    assert result.observations == ()
    assert len(result.exclusions) == 2


def test_adapter_withholds_forever_context_from_instant_duration_metrics():
    evidence = _evidence(
        evidence_id="forever",
        raw_value="10",
        period_start=None,
        period_end=None,
        period_instant=None,
        period_forever=True,
    )
    result = adapt_sec_metric_candidates_for_greenwald_comparison(
        _review(evidence)
    )
    assert result.observations == ()
    assert result.exclusions[0].evidence_id == "forever"
    assert "Forever context" in result.exclusions[0].reason


def test_adapter_keeps_unknown_dimension_identity_out_of_comparison():
    evidence = _evidence(
        evidence_id="unknown-dimensions",
        dimensions=(("axis", "member", "Member"),),
        dimension_identity=None,
    )
    result = adapt_sec_metric_candidates_for_greenwald_comparison(
        _review(evidence)
    )
    assert result.observations == ()
    assert "Dimensional identity is unresolved" in result.exclusions[0].reason


def test_adapted_observations_flow_into_existing_comparison_with_provenance():
    first = _evidence(evidence_id="inline:1")
    second = _evidence(
        evidence_id="native:2",
        source_kind="native_xbrl",
        raw_value="120.50",
        source_record=SimpleNamespace(decimal_value=Decimal("120.50")),
    )
    review = SecUnifiedGreenwaldMetricCandidateReview(
        candidates=(
            _review(first).candidates[0],
            _review(second).candidates[0],
        ),
        warnings=(),
    )
    adapted = adapt_sec_metric_candidates_for_greenwald_comparison(review)
    comparisons = compare_greenwald_evidence(list(adapted.observations))
    assert len(comparisons) == 1
    assert comparisons[0].status == "conflict"
    assert comparisons[0].left_evidence_id == "inline:1"
    assert comparisons[0].right_evidence_id == "native:2"
    assert comparisons[0].value_delta == Decimal("-5.00")


def test_inline_scale_and_sign_use_parser_validated_decimal_not_lexical_text():
    evidence = _evidence(
        evidence_id="scaled-inline",
        raw_value="1.25",
        source_record=SimpleNamespace(decimal_value=Decimal("-1250")),
    )
    result = adapt_sec_metric_candidates_for_greenwald_comparison(
        _review(evidence)
    )
    assert result.observations[0].value == Decimal("-1250")


def test_inline_unresolved_numeric_transform_is_excluded():
    evidence = _evidence(
        evidence_id="untransformed-inline",
        raw_value="1,250",
        source_record=SimpleNamespace(decimal_value=None),
    )
    result = adapt_sec_metric_candidates_for_greenwald_comparison(
        _review(evidence)
    )
    assert result.observations == ()
    assert "validated Decimal transformation" in result.exclusions[0].reason


def test_adapter_uses_explicit_instant_metric_mapping_for_note_end_date():
    evidence = _evidence(
        evidence_id="note-instant",
        source_kind="financial_statement_notes",
        period_start=None,
        period_end="2025-12-31",
        period_instant=None,
        context_ref=None,
    )
    instant_mapping = replace(
        DEFAULT_METRIC_DEFINITIONS[0],
        metric="total_assets",
        tag="Assets",
        period_type="instant",
    )
    candidate = replace(
        _review(evidence).candidates[0],
        metric="total_assets",
        mapping=instant_mapping,
    )
    review = SecUnifiedGreenwaldMetricCandidateReview(
        candidates=(candidate,),
        warnings=(),
    )
    result = adapt_sec_metric_candidates_for_greenwald_comparison(review)
    assert result.observations[0].period_kind == "instant"
    assert result.observations[0].period_start.isoformat() == "2025-12-31"
    assert result.observations[0].period_end.isoformat() == "2025-12-31"
