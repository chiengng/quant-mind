"""Offline tests for the unified Greenwald SEC collection flow."""

from datetime import date
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock

import pytest

from quantmind.flows import sec_greenwald_research as flow
from quantmind.preprocess.sec_edgar import SecIssuer

USER_AGENT = "QuantMind SEC research contact@example.org"


def _cfg(*, user_agent: str = USER_AGENT, forms: tuple[str, ...] = ("10-K",)):
    return SimpleNamespace(
        user_agent=user_agent,
        forms=forms,
        start_date=date(2025, 1, 1),
        end_date=date(2026, 12, 21),
        max_period_archives=96,
        max_documents=1,
        max_hits=1_000,
        max_candidate_documents=100,
        dataset_urls=(),
    )


@pytest.mark.asyncio
async def test_collects_and_returns_every_source_family(monkeypatch):
    issuer = SecIssuer("0000000123", "Example Corporation")
    financials = SimpleNamespace(
        issuer=issuer,
        facts=(),
        filings=(),
        sources=(),
        warnings=("financials warning",),
    )
    notes = SimpleNamespace(
        datasets=(), sources=(), warnings=("notes warning",)
    )
    archive = SimpleNamespace(
        documents=(), sources=(), warnings=("archive warning",)
    )
    inline = SimpleNamespace(
        documents=(), sources=(), warnings=("inline warning",)
    )
    native = SimpleNamespace(
        documents=(), sources=(), warnings=("native warning",)
    )
    taxonomy_document = SimpleNamespace(
        filing=SimpleNamespace(accession_number="0000000001-25-000001"),
        data=object(),
        source=object(),
        taxonomy_sources=(),
    )
    taxonomy = SimpleNamespace(
        documents=(taxonomy_document,),
        sources=(),
        warnings=("taxonomy warning",),
    )
    ownership = SimpleNamespace(
        hits=(), sources=(), warnings=("ownership warning",)
    )
    ownership_documents = SimpleNamespace(
        documents=(), sources=(), warnings=("ownership documents warning",)
    )
    insiders = SimpleNamespace(
        datasets=(), sources=(), warnings=("insider warning",)
    )
    form13f = SimpleNamespace(
        datasets=(), sources=(), warnings=("13F warning",)
    )
    notes_index = object()
    financial_evidence = object()
    narrative_index = SimpleNamespace(sections=())
    table_index = object()
    risk_index = object()
    coverage = SimpleNamespace(warnings=("coverage warning",))
    dossier = SimpleNamespace(warnings=("dossier warning",))
    readiness = object()
    metric_review = SimpleNamespace(candidates=())
    unified_review = SimpleNamespace(
        metric_review=SimpleNamespace(),
        warnings=("unified review warning",),
        observations=(),
        comparisons=(),
        exclusions=(),
    )
    review_bundle = SimpleNamespace(
        warnings=(),
        unified_metric_candidates=unified_review.metric_review,
    )

    async_mocks = {
        "collect_sec_financials": AsyncMock(return_value=financials),
        "collect_sec_financial_statement_notes": AsyncMock(return_value=notes),
        "collect_sec_filing_archive": AsyncMock(return_value=archive),
        "collect_sec_inline_xbrl": AsyncMock(return_value=inline),
        "collect_sec_xbrl_instances": AsyncMock(return_value=native),
        "collect_sec_taxonomy": AsyncMock(return_value=taxonomy),
        "search_sec_beneficial_ownership": AsyncMock(return_value=ownership),
        "collect_sec_beneficial_ownership_documents": AsyncMock(
            return_value=ownership_documents
        ),
        "collect_sec_insider_transactions": AsyncMock(return_value=insiders),
        "collect_sec_form13f_holdings": AsyncMock(return_value=form13f),
    }
    fact_history = object()
    capex_review = SimpleNamespace(warnings=())
    unusual_review = SimpleNamespace(warnings=())
    narrative_unusual_review = SimpleNamespace(warnings=())
    narrative_capex_review = SimpleNamespace(warnings=())
    sync_mocks = {
        "index_sec_financial_statement_notes": Mock(return_value=notes_index),
        "index_sec_financial_evidence": Mock(return_value=financial_evidence),
        "index_sec_filing_narratives": Mock(return_value=narrative_index),
        "index_sec_filing_tables": Mock(return_value=table_index),
        "index_sec_capital_structure_risk": Mock(return_value=risk_index),
        "index_sec_evidence_coverage": Mock(return_value=coverage),
        "index_sec_greenwald_dossier": Mock(return_value=dossier),
        "assess_sec_greenwald_readiness": Mock(return_value=readiness),
        "index_sec_fact_version_history": Mock(return_value=fact_history),
        "assess_sec_capex_reinvestment": Mock(return_value=capex_review),
        "index_sec_unusual_item_leads": Mock(return_value=unusual_review),
        "index_sec_narrative_unusual_item_leads": Mock(
            return_value=narrative_unusual_review
        ),
        "index_sec_capex_intent_narrative_leads": Mock(
            return_value=narrative_capex_review
        ),
        "map_sec_greenwald_metric_candidates": Mock(return_value=metric_review),
        "review_sec_unified_evidence_for_greenwald": Mock(
            return_value=unified_review
        ),
        "build_sec_greenwald_tax_rate_review": Mock(
            return_value=SimpleNamespace(warnings=("tax warning",))
        ),
        "build_sec_greenwald_margin_review": Mock(
            return_value=SimpleNamespace(warnings=("margin warning",))
        ),
        "build_sec_greenwald_review_bundle": Mock(return_value=review_bundle),
    }
    for name, mock in (*async_mocks.items(), *sync_mocks.items()):
        monkeypatch.setattr(flow, name, mock)

    config_values = {
        "financials_cfg": _cfg(forms=("10-K", "10-Q")),
        "financial_statement_notes_cfg": _cfg(forms=("10-K", "10-Q", "8-K")),
        "filing_archive_cfg": _cfg(forms=("10-K", "10-Q", "8-K", "DEF 14A")),
        "inline_xbrl_cfg": _cfg(forms=("10-K", "10-Q")),
        "xbrl_instance_cfg": _cfg(forms=("10-K", "10-Q")),
        "taxonomy_cfg": _cfg(forms=("10-K", "10-Q")),
        "ownership_search_cfg": _cfg(
            forms=("SC 13D", "SC 13D/A", "SC 13G", "SC 13G/A")
        ),
        "insider_transactions_cfg": _cfg(
            forms=("3", "3/A", "4", "4/A", "5", "5/A")
        ),
        "form13f_cfg": _cfg(forms=("13F-HR", "13F-HR/A")),
    }
    bundle = await flow.collect_sec_greenwald_research(
        "EXM",
        **config_values,
        cusips=("123456789",),
    )

    assert bundle.issuer == issuer
    assert bundle.financials is financials
    assert bundle.financial_statement_notes is notes
    assert bundle.filing_archive is archive
    assert bundle.inline_xbrl is inline
    assert bundle.native_xbrl is native
    assert bundle.taxonomy is taxonomy
    assert bundle.ownership_search is ownership
    assert bundle.ownership_documents is ownership_documents
    assert bundle.insider_transactions is insiders
    assert bundle.form13f is form13f
    assert bundle.financial_statement_notes_index is notes_index
    assert bundle.financial_evidence is financial_evidence
    assert bundle.unified_evidence_review is unified_review
    assert (
        bundle.review_bundle.unified_metric_candidates
        is unified_review.metric_review
    )
    assert bundle.filing_narratives is narrative_index
    assert bundle.filing_tables is table_index
    assert bundle.capital_structure_risk is risk_index
    assert bundle.fact_version_history is fact_history
    assert bundle.capex_reinvestment is capex_review
    assert bundle.unusual_items is unusual_review
    assert bundle.narrative_unusual_items is narrative_unusual_review
    assert bundle.narrative_capex_intent is narrative_capex_review
    assert bundle.coverage_report is coverage
    assert bundle.dossier is dossier
    assert bundle.readiness is readiness
    assert bundle.review_bundle is review_bundle
    readiness_kwargs = sync_mocks[
        "assess_sec_greenwald_readiness"
    ].call_args.kwargs
    assert readiness_kwargs["fact_version_history"] is fact_history
    assert readiness_kwargs["capex_reinvestment"] is capex_review
    assert readiness_kwargs["unusual_items"] is unusual_review
    assert (
        readiness_kwargs["narrative_unusual_items"] is narrative_unusual_review
    )
    assert readiness_kwargs["narrative_capex_intent"] is narrative_capex_review
    assert len(bundle.source_scopes) == 10
    assert bundle.source_scopes[0].forms == ("10-K", "10-Q")
    assert bundle.source_scopes[0].record_limit is None
    assert bundle.source_scopes[0].records_collected == 0
    assert bundle.source_scopes[-1].source_family == "form13f"
    assert bundle.source_scopes[-1].record_limit == 96
    assert bundle.source_scopes[-1].records_collected == 0
    assert set(bundle.warnings) == {
        "financials warning",
        "notes warning",
        "archive warning",
        "inline warning",
        "native warning",
        "taxonomy warning",
        "ownership warning",
        "ownership documents warning",
        "insider warning",
        "13F warning",
        "unified review warning",
        "coverage warning",
        "dossier warning",
        "No Inline or native XBRL filing documents were available for dimensional review. This is not evidence that the issuer has no dimensional disclosures.",
    }
    async_mocks["collect_sec_form13f_holdings"].assert_awaited_once_with(
        ("123456789",), cfg=config_values["form13f_cfg"]
    )
    margin_review = sync_mocks["build_sec_greenwald_margin_review"].return_value
    review_kwargs = sync_mocks["build_sec_greenwald_review_bundle"].call_args
    assert review_kwargs.args == ((),)
    assert review_kwargs.kwargs["expected_cik"] == issuer.cik
    assert review_kwargs.kwargs["dimensional_taxonomy"] == ()
    assert review_kwargs.kwargs["metric_candidates"] is metric_review
    assert review_kwargs.kwargs["segment_disclosures"] == ()
    assert review_kwargs.kwargs["segment_table_indexes"] == (table_index,)
    assert review_kwargs.kwargs["asset_claim_table_indexes"] == (table_index,)
    assert review_kwargs.kwargs["margin_review"] is margin_review
    tax_review = sync_mocks["build_sec_greenwald_tax_rate_review"].return_value
    assert review_kwargs.kwargs["tax_rate_review"] is tax_review
    assert review_kwargs.kwargs["readiness"] is readiness
    sync_mocks["build_sec_greenwald_tax_rate_review"].assert_called_once_with(
        metric_review
    )
    sync_mocks["build_sec_greenwald_margin_review"].assert_called_once_with(
        metric_review
    )
    readiness_kwargs = sync_mocks[
        "assess_sec_greenwald_readiness"
    ].call_args.kwargs
    assert readiness_kwargs["metric_candidates"] is metric_review
    assert readiness_kwargs["capital_structure_risk"] is risk_index
    assert readiness_kwargs["segment_disclosures"] == ()
    assert readiness_kwargs["segment_table_indexes"] == (table_index,)
    assert readiness_kwargs["asset_claim_table_indexes"] == (table_index,)
    review_bundle_kwargs = sync_mocks[
        "build_sec_greenwald_review_bundle"
    ].call_args.kwargs
    assert review_bundle_kwargs["expected_cik"] == issuer.cik
    assert (
        review_bundle_kwargs["narrative_sections"] == narrative_index.sections
    )
    assert review_bundle_kwargs["capital_structure_risk"] is risk_index
    assert review_bundle_kwargs["metric_candidates"] is metric_review
    assert (
        review_bundle_kwargs["fact_version_history"]
        is sync_mocks["index_sec_fact_version_history"].return_value
    )
    assert (
        review_bundle_kwargs["capex_reinvestment"]
        is sync_mocks["assess_sec_capex_reinvestment"].return_value
    )
    assert (
        review_bundle_kwargs["unusual_items"]
        is sync_mocks["index_sec_unusual_item_leads"].return_value
    )
    assert (
        review_bundle_kwargs["narrative_unusual_items"]
        is sync_mocks["index_sec_narrative_unusual_item_leads"].return_value
    )
    assert (
        review_bundle_kwargs["narrative_capex_intent"]
        is sync_mocks["index_sec_capex_intent_narrative_leads"].return_value
    )
    assert review_bundle_kwargs["taxonomies_by_accession"] == {
        "0000000001-25-000001": taxonomy_document.data
    }

    readiness_kwargs = sync_mocks[
        "assess_sec_greenwald_readiness"
    ].call_args
    assert (
        readiness_kwargs.kwargs["unified_metric_candidates"]
        is unified_review.metric_review
    )
    review_bundle_kwargs = sync_mocks[
        "build_sec_greenwald_review_bundle"
    ].call_args
    assert (
        review_bundle_kwargs.kwargs["unified_metric_candidates"]
        is unified_review.metric_review
    )
    unified_review_kwargs = sync_mocks[
        "review_sec_unified_evidence_for_greenwald"
    ].call_args
    assert unified_review_kwargs.args == (financial_evidence,)
    assert unified_review_kwargs.kwargs["taxonomies_by_accession"] == {
        "0000000001-25-000001": taxonomy_document.data
    }
    metric_kwargs = sync_mocks["map_sec_greenwald_metric_candidates"].call_args
    assert metric_kwargs.args == (financials.facts,)
    assert metric_kwargs.kwargs["taxonomies_by_accession"] == {
        "0000000001-25-000001": taxonomy_document.data
    }
    assert metric_kwargs.kwargs["company_facts_source"] is None
    coverage_kwargs = sync_mocks["index_sec_evidence_coverage"].call_args.kwargs
    assert coverage_kwargs["ownership_search"] is ownership
    assert coverage_kwargs["ownership_documents"] is ownership_documents
    assert coverage_kwargs["insider_transactions"] is insiders
    assert coverage_kwargs["form13f"] is form13f
    dossier_kwargs = sync_mocks["index_sec_greenwald_dossier"].call_args.kwargs
    assert dossier_kwargs["ownership_documents"] is ownership_documents
    async_mocks[
        "collect_sec_beneficial_ownership_documents"
    ].assert_awaited_once_with(
        issuer,
        ownership,
        cfg=config_values["ownership_search_cfg"],
        archive_cfg=config_values["filing_archive_cfg"],
    )


def test_native_dimensional_reviews_use_matching_accession_taxonomy(
    monkeypatch,
):
    native_source = SimpleNamespace(url="https://sec.example/instance.xml")
    taxonomy_source = SimpleNamespace(url="https://sec.example/schema.xsd")
    filing = SimpleNamespace(accession_number="0000000001-25-000002")
    native_document = SimpleNamespace(
        filing=filing, data=SimpleNamespace(units=()), source=native_source
    )
    taxonomy_document = SimpleNamespace(
        filing=filing,
        data=object(),
        source=taxonomy_source,
        taxonomy_sources=(),
    )
    inventory = SimpleNamespace(observations=(object(),), warnings=())
    assessment = SimpleNamespace(assessments=(object(),), warnings=())
    monkeypatch.setattr(
        flow,
        "inventory_native_dimensional_facts",
        Mock(return_value=inventory),
    )
    matcher = Mock(return_value=assessment)
    monkeypatch.setattr(
        flow, "assess_dimensional_facts_against_taxonomy", matcher
    )
    segment_assessment = SimpleNamespace(warnings=(), candidates=())
    segment_matcher = Mock(return_value=segment_assessment)
    monkeypatch.setattr(
        flow, "assess_sec_greenwald_segment_disclosures", segment_matcher
    )

    reviews, segment_reviews, warnings = (
        flow._index_dimensional_taxonomy_reviews(
            SimpleNamespace(documents=()),
            SimpleNamespace(documents=(taxonomy_document,)),
            SimpleNamespace(documents=(native_document,)),
        )
    )

    assert warnings == ()
    assert len(segment_reviews) == 1
    assert segment_reviews[0].filing is filing
    assert segment_reviews[0].inline_source is None
    assert segment_reviews[0].native_source is native_source
    assert segment_reviews[0].review is segment_assessment
    assert len(reviews) == 1
    assert reviews[0].filing is filing
    assert reviews[0].inline_source is None
    assert reviews[0].native_source is native_source
    assert reviews[0].taxonomy_sources == (taxonomy_source,)
    assert reviews[0].review is assessment
    matcher.assert_called_once_with(inventory, taxonomy_document.data)
    segment_matcher.assert_called_once_with(
        inventory, assessment, units=(), taxonomy_data=taxonomy_document.data
    )


def test_dimensional_reviews_match_inline_and_taxonomy_by_accession(
    monkeypatch,
):
    inline_source = SimpleNamespace(url="https://sec.example/inline.htm")
    taxonomy_source = SimpleNamespace(url="https://sec.example/schema.xsd")
    filing = SimpleNamespace(accession_number="0000000001-25-000001")
    inline_document = SimpleNamespace(
        filing=filing, data=SimpleNamespace(units=()), source=inline_source
    )
    taxonomy_document = SimpleNamespace(
        filing=filing,
        data=object(),
        source=taxonomy_source,
        taxonomy_sources=(),
    )
    inventory = SimpleNamespace(observations=(object(),), warnings=())
    assessment = SimpleNamespace(assessments=(object(),), warnings=())
    monkeypatch.setattr(
        flow,
        "inventory_inline_dimensional_facts",
        Mock(return_value=inventory),
    )
    matcher = Mock(return_value=assessment)
    monkeypatch.setattr(
        flow, "assess_dimensional_facts_against_taxonomy", matcher
    )
    segment_assessment = SimpleNamespace(warnings=(), candidates=())
    segment_matcher = Mock(return_value=segment_assessment)
    monkeypatch.setattr(
        flow, "assess_sec_greenwald_segment_disclosures", segment_matcher
    )

    (
        reviews,
        segment_reviews,
        warnings,
    ) = flow._index_dimensional_taxonomy_reviews(
        SimpleNamespace(documents=(inline_document,)),
        SimpleNamespace(documents=(taxonomy_document,)),
    )

    assert warnings == ()
    assert len(reviews) == 1
    assert len(segment_reviews) == 1
    assert segment_reviews[0].filing is filing
    assert segment_reviews[0].inline_source is inline_source
    assert segment_reviews[0].taxonomy_sources == (taxonomy_source,)
    assert segment_reviews[0].review is segment_assessment
    assert reviews[0].filing is filing
    assert reviews[0].inline_source is inline_source
    assert reviews[0].taxonomy_sources == (taxonomy_source,)
    assert reviews[0].review is assessment
    matcher.assert_called_once_with(inventory, taxonomy_document.data)
    segment_matcher.assert_called_once_with(
        inventory,
        assessment,
        units=(),
        taxonomy_data=taxonomy_document.data,
    )


@pytest.mark.asyncio
async def test_form13f_requires_caller_supplied_cusips():
    config_values = {
        "financials_cfg": _cfg(),
        "financial_statement_notes_cfg": _cfg(),
        "filing_archive_cfg": _cfg(),
        "inline_xbrl_cfg": _cfg(),
        "xbrl_instance_cfg": _cfg(),
        "taxonomy_cfg": _cfg(),
        "ownership_search_cfg": _cfg(),
        "insider_transactions_cfg": _cfg(),
    }
    with pytest.raises(ValueError, match="caller-supplied"):
        await flow.collect_sec_greenwald_research(
            "EXM",
            **config_values,
            form13f_cfg=_cfg(),
            cusips=(),
        )


@pytest.mark.asyncio
async def test_cusips_require_a_form13f_config():
    config_values = {
        "financials_cfg": _cfg(),
        "financial_statement_notes_cfg": _cfg(),
        "filing_archive_cfg": _cfg(),
        "inline_xbrl_cfg": _cfg(),
        "xbrl_instance_cfg": _cfg(),
        "taxonomy_cfg": _cfg(),
        "ownership_search_cfg": _cfg(),
        "insider_transactions_cfg": _cfg(),
    }
    with pytest.raises(ValueError, match="SecForm13FCfg"):
        await flow.collect_sec_greenwald_research(
            "EXM",
            **config_values,
            cusips=("123456789",),
        )


@pytest.mark.asyncio
async def test_all_collectors_must_use_the_same_sec_contact():
    config_values = {
        "financials_cfg": _cfg(),
        "financial_statement_notes_cfg": _cfg(
            user_agent="OtherResearch contact@example.org"
        ),
        "filing_archive_cfg": _cfg(),
        "inline_xbrl_cfg": _cfg(),
        "xbrl_instance_cfg": _cfg(),
        "taxonomy_cfg": _cfg(),
        "ownership_search_cfg": _cfg(),
        "insider_transactions_cfg": _cfg(),
    }
    with pytest.raises(ValueError, match="same SEC contact User-Agent"):
        await flow.collect_sec_greenwald_research("EXM", **config_values)


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("field", "message"),
    [
        ("financial_statement_notes_cfg", "financial_statement_notes_cfg"),
        ("insider_transactions_cfg", "insider_transactions_cfg"),
        ("form13f_cfg", "form13f_cfg"),
    ],
)
async def test_auto_discovery_requires_date_bounds_before_collection(
    field, message, monkeypatch
):
    collector = AsyncMock()
    monkeypatch.setattr(flow, "collect_sec_financials", collector)
    config_values = {
        "financials_cfg": _cfg(),
        "financial_statement_notes_cfg": _cfg(),
        "filing_archive_cfg": _cfg(),
        "inline_xbrl_cfg": _cfg(),
        "xbrl_instance_cfg": _cfg(),
        "taxonomy_cfg": _cfg(),
        "ownership_search_cfg": _cfg(),
        "insider_transactions_cfg": _cfg(),
    }
    missing_bounds = _cfg()
    missing_bounds.start_date = None
    missing_bounds.end_date = None
    if field == "form13f_cfg":
        config_values[field] = missing_bounds
        kwargs = {"cusips": ("123456789",)}
    else:
        config_values[field] = missing_bounds
        kwargs = {}
    with pytest.raises(ValueError, match=message):
        await flow.collect_sec_greenwald_research(
            "EXM", **config_values, **kwargs
        )
    collector.assert_not_awaited()


@pytest.mark.asyncio
async def test_blank_ticker_or_cik_is_rejected():
    config_values = {
        "financials_cfg": _cfg(),
        "financial_statement_notes_cfg": _cfg(),
        "filing_archive_cfg": _cfg(),
        "inline_xbrl_cfg": _cfg(),
        "xbrl_instance_cfg": _cfg(),
        "taxonomy_cfg": _cfg(),
        "ownership_search_cfg": _cfg(),
        "insider_transactions_cfg": _cfg(),
    }
    with pytest.raises(ValueError, match="must not be blank"):
        await flow.collect_sec_greenwald_research(" ", **config_values)
