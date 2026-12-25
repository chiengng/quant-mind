"""Tests for the source-preserving SEC Greenwald review bundle."""

import unittest
from datetime import date
from decimal import Decimal

from quantmind.preprocess.sec_capex_intent_narrative import (
    SecCapexIntentNarrativeReview,
)
from quantmind.preprocess.sec_capex_reinvestment import (
    SecCapexReinvestmentReview,
)
from quantmind.preprocess.sec_capital_structure_risk import (
    SecCapitalStructureRiskIndex,
)
from quantmind.preprocess.sec_edgar import SecFact, SecFiling, SecSource
from quantmind.preprocess.sec_fact_version_history import SecFactVersionHistory
from quantmind.preprocess.sec_filing_narratives import SecFilingNarrativeSection
from quantmind.preprocess.sec_filing_tables import SecFilingTableIndex
from quantmind.preprocess.sec_greenwald_margins import (
    SecGreenwaldMarginContext,
    SecGreenwaldMarginReview,
    build_sec_greenwald_margin_review,
)
from quantmind.preprocess.sec_greenwald_metric_candidates import (
    SecGreenwaldMetricCandidateReview,
)
from quantmind.preprocess.sec_greenwald_metric_candidates_unified import (
    SecUnifiedGreenwaldMetricCandidateReview,
)
from quantmind.preprocess.sec_greenwald_review_bundle import (
    SecGreenwaldSegmentReview,
    build_sec_greenwald_review_bundle,
)
from quantmind.preprocess.sec_greenwald_segment_disclosures import (
    SecGreenwaldSegmentDisclosureReview,
)
from quantmind.preprocess.sec_greenwald_segment_tables import (
    SecGreenwaldSegmentTableReview,
)
from quantmind.preprocess.sec_greenwald_tax_rate import (
    SecGreenwaldTaxRateContext,
    SecGreenwaldTaxRateReview,
    build_sec_greenwald_tax_rate_review,
)
from quantmind.preprocess.sec_narrative_unusual_items import (
    SecNarrativeUnusualItemReview,
)
from quantmind.preprocess.sec_unusual_items import SecUnusualItemReview


def fact(cik: str = "1", tag: str = "GoodwillImpairmentLoss") -> SecFact:
    return SecFact(
        cik=cik,
        taxonomy="us-gaap",
        tag=tag,
        label=tag,
        value=Decimal("10"),
        unit="USD",
        start=date(2024, 1, 1),
        end=date(2024, 12, 31),
        accession_number="0001",
        form="10-K",
        filed=date(2025, 2, 15),
        fiscal_year=2024,
        fiscal_period="FY",
        frame=None,
    )


class SecGreenwaldReviewBundleTests(unittest.TestCase):
    def test_bundle_retains_original_and_amended_fact_versions(self):
        original = fact()
        amended = SecFact(
            cik=original.cik,
            taxonomy=original.taxonomy,
            tag=original.tag,
            label=original.label,
            value=Decimal("12"),
            unit=original.unit,
            start=original.start,
            end=original.end,
            accession_number="0001-amended",
            form="10-K/A",
            filed=date(2025, 5, 15),
            fiscal_year=original.fiscal_year,
            fiscal_period=original.fiscal_period,
            frame=original.frame,
        )

        bundle = build_sec_greenwald_review_bundle((original, amended))

        self.assertEqual(len(bundle.fact_version_history.versions), 2)
        versions = bundle.fact_version_history.versions
        self.assertEqual(
            [item.accession_number for item in versions],
            ["0001", "0001-amended"],
        )
        self.assertEqual([item.form for item in versions], ["10-K", "10-K/A"])
        self.assertEqual(
            [item.is_amendment for item in versions], [False, True]
        )
        self.assertEqual(
            len(bundle.fact_version_history.revision_candidates), 1
        )
        self.assertEqual(
            bundle.fact_version_history.revision_candidates[0].distinct_values,
            ("10", "12"),
        )

    def test_builds_independent_reviews_and_preserves_original_fact(self):
        source = fact()
        bundle = build_sec_greenwald_review_bundle((source,))
        self.assertEqual(bundle.issuer_cik, "0000000001")
        self.assertEqual(bundle.fact_count, 1)
        self.assertEqual(len(bundle.unusual_items.leads), 1)
        self.assertIs(bundle.unusual_items.leads[0].fact, source)
        self.assertIsNone(bundle.dimensional_taxonomy)
        self.assertTrue(any("not supplied" in item for item in bundle.warnings))

    def test_includes_narrative_capex_intent_discovery(self):
        section = SecFilingNarrativeSection(
            accession_number="0000000001-25-000001",
            issuer_cik="1",
            issuer_name="Example Corp",
            form="10-K",
            filing_date=date(2025, 2, 15),
            report_date=date(2024, 12, 31),
            primary_document="example-20241231.htm",
            filename="example-20241231.htm",
            is_primary=True,
            content_type="text/html",
            extraction_status="html_extracted",
            section_order=4,
            section_id="item-7",
            heading="Management Discussion and Analysis",
            heading_kind="sec_item",
            heading_level=2,
            heading_path=("Part II", "Item 7"),
            line_start=100,
            line_end=100,
            text="Maintenance capital expenditures supported existing facilities.",
            topics=("operating_performance",),
            matched_terms=(),
            source_url="https://www.sec.gov/Archives/edgar/data/1/example.htm",
            source_sha256="a" * 64,
            source_retrieved_at="2025-02-16T00:00:00Z",
        )
        bundle = build_sec_greenwald_review_bundle(
            (fact(),), narrative_sections=(section,)
        )

        self.assertEqual(len(bundle.narrative_capex_intent.leads), 1)
        self.assertIs(bundle.narrative_capex_intent.leads[0].section, section)
        self.assertIn(
            "do not establish", bundle.narrative_capex_intent.warnings[0]
        )

    def test_preserves_metric_and_segment_review_objects_and_warnings(self):
        metric_review = SecGreenwaldMetricCandidateReview(
            candidates=(),
            unmapped_facts=(),
            warnings=("metric warning",),
        )
        unified_metric_review = SecUnifiedGreenwaldMetricCandidateReview(
            candidates=(),
            warnings=("unified metric warning",),
        )
        filing = SecFiling(
            cik="0000000001",
            accession_number="0000000001-25-000001",
            form="10-K",
            filing_date=date(2025, 2, 15),
            report_date=date(2024, 12, 31),
            primary_document="annual.htm",
        )
        inline_source = SecSource(
            url="https://sec.example/annual.htm",
            sha256="a" * 64,
            retrieved_at="2026-12-24T12:00:00+00:00",
        )
        segment_review = SecGreenwaldSegmentReview(
            filing=filing,
            inline_source=inline_source,
            taxonomy_sources=(),
            review=SecGreenwaldSegmentDisclosureReview(
                candidates=(),
                observation_count=0,
                dimension_count=0,
                warnings=("segment warning",),
            ),
        )
        bundle = build_sec_greenwald_review_bundle(
            (fact(),),
            metric_candidates=metric_review,
            unified_metric_candidates=unified_metric_review,
            segment_disclosures=(segment_review,),
        )
        self.assertIs(bundle.metric_candidates, metric_review)
        self.assertIs(bundle.unified_metric_candidates, unified_metric_review)
        self.assertEqual(bundle.segment_disclosures, (segment_review,))
        self.assertIn("metric warning", bundle.warnings)
        self.assertIn("unified metric warning", bundle.warnings)
        self.assertIn("segment warning", bundle.warnings)

    def test_preserves_reported_tax_rate_review(self):
        metric_review = SecGreenwaldMetricCandidateReview(
            candidates=(),
            unmapped_facts=(),
            warnings=(),
        )
        tax_review = build_sec_greenwald_tax_rate_review(metric_review)
        bundle = build_sec_greenwald_review_bundle(
            (fact(),), tax_rate_review=tax_review
        )
        self.assertIs(bundle.tax_rate_review, tax_review)
        for warning in tax_review.warnings:
            self.assertIn(warning, bundle.warnings)

    def test_assembles_ltm_and_valuation_input_reviews(self):
        metric_review = SecGreenwaldMetricCandidateReview(
            candidates=(),
            unmapped_facts=(),
            warnings=(),
        )
        bundle = build_sec_greenwald_review_bundle(
            (fact(),), metric_candidates=metric_review
        )

        self.assertIsNotNone(bundle.ltm_candidates)
        self.assertIsNotNone(bundle.valuation_inputs)
        self.assertIs(bundle.valuation_inputs.ltm_review, bundle.ltm_candidates)
        earnings_power = next(
            item
            for item in bundle.valuation_inputs.family_reviews
            if item.family == "earnings_power"
        )
        self.assertEqual(earnings_power.ltm_candidate_count, 0)
        self.assertTrue(
            any("unknown, not zero" in item for item in bundle.warnings)
        )

    def test_preserves_reported_margin_review(self):
        metric_review = SecGreenwaldMetricCandidateReview(
            candidates=(),
            unmapped_facts=(),
            warnings=(),
        )
        margin_review = build_sec_greenwald_margin_review(metric_review)
        bundle = build_sec_greenwald_review_bundle(
            (fact(),), margin_review=margin_review
        )
        self.assertIs(bundle.margin_review, margin_review)
        for warning in margin_review.warnings:
            self.assertIn(warning, bundle.warnings)

    def test_rejects_mixed_issuer_facts(self):
        with self.assertRaisesRegex(ValueError, "one issuer"):
            build_sec_greenwald_review_bundle((fact("1"), fact("2")))

    def test_rejects_expected_issuer_mismatch(self):
        with self.assertRaisesRegex(ValueError, "expected issuer"):
            build_sec_greenwald_review_bundle((fact("1"),), expected_cik="2")

    def test_empty_facts_are_unknown_not_zero(self):
        bundle = build_sec_greenwald_review_bundle((), expected_cik="1")
        self.assertEqual(bundle.issuer_cik, "0000000001")
        self.assertEqual(bundle.fact_count, 0)
        self.assertTrue(
            any("unknown coverage" in item for item in bundle.warnings)
        )
        self.assertEqual(bundle.unusual_items.leads, ())
        self.assertTrue(
            any(
                "not evidence" in item for item in bundle.unusual_items.warnings
            )
        )

    def test_builds_segment_table_reviews_from_supplied_indexes(self):
        table_index = SecFilingTableIndex(
            issuer_cik="1",
            issuer_name="Example",
            tables=(),
            footnotes=(),
            warnings=("table index warning",),
        )
        bundle = build_sec_greenwald_review_bundle(
            (fact(),),
            segment_table_indexes=(table_index,),
            asset_claim_table_indexes=(table_index,),
        )

        self.assertEqual(len(bundle.segment_tables), 1)
        self.assertIsInstance(
            bundle.segment_tables[0], SecGreenwaldSegmentTableReview
        )
        self.assertEqual(bundle.segment_tables[0].table_count, 0)
        self.assertEqual(len(bundle.segment_table_values), 1)
        self.assertEqual(bundle.segment_table_values[0].table_count, 0)
        self.assertEqual(len(bundle.asset_claim_tables), 1)
        self.assertEqual(bundle.asset_claim_tables[0].table_count, 0)
        self.assertEqual(len(bundle.asset_claim_table_values), 1)
        self.assertEqual(bundle.asset_claim_table_values[0].table_count, 0)
        self.assertTrue(
            any(
                "unknown" in warning
                for warning in bundle.asset_claim_table_values[0].warnings
            )
        )
        for warning in bundle.asset_claim_table_values[0].warnings:
            self.assertIn(warning, bundle.warnings)
        self.assertTrue(
            any(
                "unknown" in warning
                for warning in bundle.segment_tables[0].warnings
            )
        )
        self.assertIn("table index warning", bundle.warnings)

    def test_missing_segment_table_indexes_remain_unknown(self):
        bundle = build_sec_greenwald_review_bundle((fact(),))
        self.assertIsNone(bundle.segment_tables)
        self.assertIsNone(bundle.segment_table_values)
        self.assertIsNone(bundle.asset_claim_tables)
        self.assertIsNone(bundle.asset_claim_table_values)
        self.assertTrue(
            any(
                "table-level business-mix coverage is unknown" in warning
                for warning in bundle.warnings
            )
        )

    def test_segment_table_indexes_establish_issuer_when_facts_are_empty(self):
        table_index = SecFilingTableIndex(
            issuer_cik="1234",
            issuer_name="Example",
            tables=(),
            footnotes=(),
            warnings=(),
        )
        bundle = build_sec_greenwald_review_bundle(
            (), segment_table_indexes=(table_index,)
        )
        self.assertEqual(bundle.issuer_cik, "0000001234")

    def test_segment_table_index_issuer_must_match_company_facts(self):
        table_index = SecFilingTableIndex(
            issuer_cik="2",
            issuer_name="Other Example",
            tables=(),
            footnotes=(),
            warnings=(),
        )
        with self.assertRaisesRegex(ValueError, "does not match"):
            build_sec_greenwald_review_bundle(
                (fact("1"),), segment_table_indexes=(table_index,)
            )

    def test_rejects_metric_candidate_review_from_another_issuer(self):
        metric_review = SecGreenwaldMetricCandidateReview(
            candidates=(),
            unmapped_facts=(fact("2"),),
            warnings=(),
        )
        with self.assertRaisesRegex(ValueError, "metric candidate review CIK"):
            build_sec_greenwald_review_bundle(
                (fact("1"),), metric_candidates=metric_review
            )

    def test_rejects_margin_review_from_another_issuer(self):
        context = SecGreenwaldMarginContext(
            cik="2",
            accession_number="0000000002-25-000001",
            period_start=date(2024, 1, 1),
            period_end=date(2024, 12, 31),
            unit="USD",
            metric="gross_profit_margin",
            observations=(),
            status="single_candidate",
        )
        review = SecGreenwaldMarginReview(
            contexts=(context,),
            warnings=(),
            unmatched_candidate_indices=(),
        )
        with self.assertRaisesRegex(ValueError, "margin review CIK"):
            build_sec_greenwald_review_bundle(
                (fact("1"),), margin_review=review
            )

    def test_rejects_tax_rate_review_from_another_issuer(self):
        context = SecGreenwaldTaxRateContext(
            cik="2",
            accession_number="0000000002-25-000001",
            period_start=date(2024, 1, 1),
            period_end=date(2024, 12, 31),
            unit="USD",
            observations=(),
            status="no_comparable_pair",
        )
        review = SecGreenwaldTaxRateReview(
            contexts=(context,),
            warnings=(),
            unmatched_tax_candidate_indices=(),
            unmatched_pretax_candidate_indices=(),
        )
        with self.assertRaisesRegex(ValueError, "tax-rate review CIK"):
            build_sec_greenwald_review_bundle(
                (fact("1"),), tax_rate_review=review
            )

    def test_infers_issuer_from_supplied_metric_candidates_without_facts(self):
        metric_review = SecGreenwaldMetricCandidateReview(
            candidates=(),
            unmapped_facts=(fact("2"),),
            warnings=(),
        )
        bundle = build_sec_greenwald_review_bundle(
            (), metric_candidates=metric_review
        )
        self.assertEqual(bundle.issuer_cik, "0000000002")

    def test_rejects_segment_disclosure_from_another_issuer(self):
        filing = SecFiling(
            cik="2",
            accession_number="0000000002-25-000001",
            form="10-K",
            filing_date=date(2025, 2, 15),
            report_date=date(2024, 12, 31),
            primary_document="annual.htm",
        )
        inline_source = SecSource(
            url="https://sec.example/other-issuer.htm",
            sha256="b" * 64,
            retrieved_at="2026-12-24T12:00:00+00:00",
        )
        segment_review = SecGreenwaldSegmentReview(
            filing=filing,
            inline_source=inline_source,
            taxonomy_sources=(),
            review=SecGreenwaldSegmentDisclosureReview(
                candidates=(),
                observation_count=0,
                dimension_count=0,
                warnings=(),
            ),
        )
        with self.assertRaisesRegex(
            ValueError, "segment disclosure review CIK"
        ):
            build_sec_greenwald_review_bundle(
                (fact("1"),), segment_disclosures=(segment_review,)
            )

    def test_preserves_supplied_specialist_reviews_without_recomputing(self):
        version_history = SecFactVersionHistory(
            versions=(),
            revision_candidates=(),
            same_accession_conflicts=(),
            warnings=(),
        )
        capex_review = SecCapexReinvestmentReview(
            candidates=(), warnings=("capex",)
        )
        unusual_review = SecUnusualItemReview(leads=(), warnings=("unusual",))
        narrative_unusual_review = SecNarrativeUnusualItemReview(
            leads=(), section_count=0, warnings=("narrative unusual",)
        )
        narrative_capex_review = SecCapexIntentNarrativeReview(
            leads=(), section_count=0, warnings=("narrative capex",)
        )

        bundle = build_sec_greenwald_review_bundle(
            (fact(),),
            fact_version_history=version_history,
            capex_reinvestment=capex_review,
            unusual_items=unusual_review,
            narrative_unusual_items=narrative_unusual_review,
            narrative_capex_intent=narrative_capex_review,
        )

        self.assertIs(bundle.fact_version_history, version_history)
        self.assertIs(bundle.capex_reinvestment, capex_review)
        self.assertIs(bundle.unusual_items, unusual_review)
        self.assertIs(bundle.narrative_unusual_items, narrative_unusual_review)
        self.assertIs(bundle.narrative_capex_intent, narrative_capex_review)
        for warning in (
            "capex",
            "unusual",
            "narrative unusual",
            "narrative capex",
        ):
            self.assertIn(warning, bundle.warnings)

    def test_rejects_supplied_specialist_review_from_another_issuer(self):
        foreign_fact = fact("2")
        unusual_review = SecUnusualItemReview(
            leads=(type("Lead", (), {"fact": foreign_fact})(),),
            warnings=(),
        )
        with self.assertRaisesRegex(ValueError, "unusual-item review CIK"):
            build_sec_greenwald_review_bundle(
                (fact("1"),), unusual_items=unusual_review
            )

    def test_preserves_capital_structure_risk_and_enforces_issuer_scope(self):
        risk = SecCapitalStructureRiskIndex(
            issuer_cik="1",
            issuer_name="Example",
            leads=(),
            warnings=("risk extraction warning",),
        )
        bundle = build_sec_greenwald_review_bundle(
            (fact("1"),),
            capital_structure_risk=risk,
        )

        self.assertIs(bundle.capital_structure_risk, risk)
        self.assertIn("risk extraction warning", bundle.warnings)

        other_issuer_risk = SecCapitalStructureRiskIndex(
            issuer_cik="2",
            issuer_name="Other Example",
            leads=(),
            warnings=(),
        )
        with self.assertRaisesRegex(ValueError, "does not match"):
            build_sec_greenwald_review_bundle(
                (fact("1"),),
                capital_structure_risk=other_issuer_risk,
            )


if __name__ == "__main__":
    unittest.main()
