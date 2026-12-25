"""Offline tests for unified SEC financial evidence indexing."""

import unittest
from dataclasses import replace
from datetime import date
from decimal import Decimal

from quantmind.preprocess.sec_edgar import (
    SecFact,
    SecFiling,
    SecFinancials,
    SecInlineXbrlCollection,
    SecInlineXbrlDocument,
    SecIssuer,
    SecSource,
    SecXbrlInstanceCollection,
    SecXbrlInstanceDocument,
)
from quantmind.preprocess.sec_inline_xbrl import (
    InlineXbrlContext,
    InlineXbrlData,
    InlineXbrlDimension,
    InlineXbrlFact,
    InlineXbrlUnit,
)
from quantmind.preprocess.sec_research_inputs import (
    SecResearchInput,
    SecResearchInputIndex,
)
from quantmind.preprocess.sec_unified_financial_evidence import (
    index_sec_financial_evidence,
)
from quantmind.preprocess.sec_xbrl_instance import (
    XbrlInstanceContext,
    XbrlInstanceData,
    XbrlInstanceDimension,
    XbrlInstanceFact,
    XbrlInstanceUnit,
)


def _source(url: str) -> SecSource:
    return SecSource(
        url=url,
        sha256="a" * 64,
        retrieved_at="2026-12-20T00:00:00+00:00",
    )


def _filing() -> SecFiling:
    return SecFiling(
        cik="0000000123",
        accession_number="0000000123-24-000001",
        form="10-K",
        filing_date=date(2024, 2, 15),
        report_date=date(2023, 12, 31),
        primary_document="annual.htm",
    )


def _company_facts() -> SecFinancials:
    fact = SecFact(
        cik="0000000123",
        taxonomy="us-gaap",
        tag="Assets",
        label="Assets",
        value=Decimal("1000.000"),
        unit="USD",
        start=None,
        end=date(2023, 12, 31),
        accession_number="0000000123-24-000001",
        form="10-K",
        filed=date(2024, 2, 15),
        fiscal_year=2023,
        fiscal_period="FY",
        frame="CY2023",
    )
    return SecFinancials(
        issuer=SecIssuer("0000000123", "Example Corp"),
        filings=(_filing(),),
        facts=(fact,),
        normalized=(),
        sources=(
            _source(
                "https://data.sec.gov/api/xbrl/companyfacts/CIK0000000123.json"
            ),
        ),
        warnings=("company facts warning",),
    )


def _notes() -> SecResearchInputIndex:
    item = SecResearchInput(
        accession_number="0000000123-24-000001",
        issuer_cik="0000000123",
        issuer_name="Example Corp",
        form="10-K",
        filing_date="20240215",
        report_period="20231231",
        fiscal_year="2023",
        fiscal_period="FY",
        table_name="num",
        source_row_number=4,
        tag="PropertyPlantAndEquipmentNet",
        taxonomy_version="us-gaap/2023",
        concept_label="Property, plant and equipment, net",
        concept_description="Carrying amount of PP&E.",
        custom_taxonomy=False,
        raw_value="123456.7800",
        unit="USD",
        period_end="20231231",
        period_quarters="0",
        dimension_hash="",
        dimension_segments="",
        record_priority="1",
        topics=("asset_base",),
        matched_terms=("propertyplantandequipment",),
        source_url="https://www.sec.gov/files/notes.zip",
        source_sha256="b" * 64,
        source_retrieved_at="2026-12-20T00:00:00+00:00",
    )
    return SecResearchInputIndex(
        issuer_cik="0000000123",
        issuer_name="Example Corp",
        facts=(item,),
        warnings=("notes warning",),
    )


def _inline() -> SecInlineXbrlCollection:
    context = InlineXbrlContext(
        id="ctx1",
        entity_scheme="http://www.sec.gov/CIK",
        entity_identifier="123",
        period_start=None,
        period_end=None,
        period_instant="2023-12-31",
        dimensions=(
            InlineXbrlDimension(
                axis="us-gaap:StatementBusinessSegmentsAxis",
                member="ex:IndustrialMember",
                kind="explicit",
                location="segment",
                axis_expanded="{http://fasb.org/us-gaap/2026}StatementBusinessSegmentsAxis",
                member_expanded="{https://example.com/issuer}IndustrialMember",
            ),
        ),
    )
    unit = InlineXbrlUnit(
        id="u1",
        measures=("iso4217:USD",),
        numerator=(),
        denominator=(),
        measures_expanded=("{http://www.xbrl.org/2003/iso4217}USD",),
    )
    fact = InlineXbrlFact(
        id="f1",
        name="us-gaap:Assets",
        fact_type="numeric",
        context_ref="ctx1",
        unit_ref="u1",
        raw_value="1,000",
        decimal_value=Decimal("1000"),
        decimals="-3",
        precision=None,
        scale=0,
        sign=None,
        format="ixt:num-dot-decimal",
        is_nil=False,
        hidden=False,
        continued_at=None,
        tuple_ref=None,
        tuple_id=None,
        concept_qname="{http://fasb.org/us-gaap/2023}Assets",
    )
    return SecInlineXbrlCollection(
        issuer=SecIssuer("0000000123", "Example Corp"),
        documents=(
            SecInlineXbrlDocument(
                filing=_filing(),
                data=InlineXbrlData(
                    contexts=(context,),
                    units=(unit,),
                    facts=(fact,),
                    warnings=(),
                ),
                source=_source(
                    "https://www.sec.gov/Archives/edgar/data/123/annual.htm"
                ),
            ),
        ),
        sources=(),
        warnings=("inline warning",),
    )


def _native() -> SecXbrlInstanceCollection:
    context = XbrlInstanceContext(
        id="nctx1",
        entity_scheme="http://www.sec.gov/CIK",
        entity_identifier="123",
        period_start=None,
        period_end=None,
        period_instant="2023-12-31",
        period_forever=False,
        dimensions=(
            XbrlInstanceDimension(
                axis="ex:ProductAxis",
                axis_expanded="{https://example.com/issuer}ProductAxis",
                member="ex:HardwareMember",
                member_expanded="{https://example.com/issuer}HardwareMember",
                kind="explicit",
                location="segment",
                member_xml=None,
                attributes=(),
            ),
        ),
        additional_content=(),
        segment_xml=None,
        scenario_xml=None,
        attributes=(),
        serialized_xml="<context/>",
    )
    unit = XbrlInstanceUnit(
        id="nu1",
        measures=("iso4217:USD",),
        measures_expanded=("{http://www.xbrl.org/2003/iso4217}USD",),
        numerator=(),
        numerator_expanded=(),
        denominator=(),
        denominator_expanded=(),
        attributes=(),
        serialized_xml="<unit/>",
    )
    fact = XbrlInstanceFact(
        fact_key="fact-1",
        id="nf1",
        concept_qname="ex:Assets",
        context_ref="nctx1",
        unit_ref="nu1",
        raw_value="1000.0",
        decimal_value=Decimal("1000.0"),
        decimals="INF",
        precision=None,
        is_nil=False,
        language=None,
        fraction_numerator=None,
        fraction_denominator=None,
        parent_tuple_key=None,
        attributes=(),
        serialized_xml="<ex:Assets>1000.0</ex:Assets>",
    )
    data = XbrlInstanceData(
        namespace="",
        namespace_bindings=(),
        root_attributes=(),
        contexts=(context,),
        units=(unit,),
        facts=(fact,),
        tuples=(),
        dts_references=(),
        footnotes=(),
        footnote_locators=(),
        footnote_relationships=(),
        warnings=(),
    )
    return SecXbrlInstanceCollection(
        issuer=SecIssuer("0000000123", "Example Corp"),
        documents=(
            SecXbrlInstanceDocument(
                filing=_filing(),
                filename="example.xbrl",
                data=data,
                source=_source(
                    "https://www.sec.gov/Archives/edgar/data/123/example.xbrl"
                ),
            ),
        ),
        sources=(),
        warnings=("native warning",),
    )


class SecUnifiedFinancialEvidenceTests(unittest.TestCase):
    def test_unifies_all_sources_and_retains_source_objects(self):
        index = index_sec_financial_evidence(
            company_facts=_company_facts(),
            financial_statement_notes=_notes(),
            inline_xbrl=_inline(),
            native_xbrl=_native(),
        )
        self.assertEqual(index.issuer_cik, "0000000123")
        self.assertEqual(index.evidence_count, 4)
        self.assertEqual(
            dict(index.source_counts),
            {
                "company_facts": 1,
                "financial_statement_notes": 1,
                "inline_xbrl": 1,
                "native_xbrl": 1,
            },
        )
        for warning in (
            "company facts warning",
            "notes warning",
            "inline warning",
            "native warning",
        ):
            self.assertIn(warning, index.warnings)

        company = index.by_source_kind("company_facts")[0]
        self.assertEqual(company.raw_value, "1000.000")
        self.assertEqual(company.report_date, "2023-12-31")
        self.assertEqual(company.period_instant, "2023-12-31")
        self.assertIsNone(company.period_start)
        self.assertEqual(company.period_end, "2023-12-31")
        self.assertIsNone(company.period_forever)
        self.assertIsNotNone(company.source)
        self.assertIn("companyfacts", company.source.url)
        self.assertIsInstance(company.source_record, SecFact)

        notes = index.by_source_kind("financial_statement_notes")[0]
        self.assertEqual(notes.raw_value, "123456.7800")
        self.assertEqual(
            notes.source.retrieved_at,
            "2026-12-20T00:00:00+00:00",
        )
        self.assertIsInstance(notes.source_record, SecResearchInput)

        inline = index.by_source_kind("inline_xbrl")[0]
        self.assertEqual(inline.raw_value, "1,000")
        self.assertEqual(inline.context_ref, "ctx1")
        self.assertFalse(inline.period_forever)
        self.assertEqual(inline.unit, "USD")
        self.assertEqual(
            inline.dimensions[0],
            (
                "us-gaap:StatementBusinessSegmentsAxis",
                "ex:IndustrialMember",
                "explicit",
            ),
        )
        self.assertEqual(
            inline.dimension_identity,
            (
                (
                    "{http://fasb.org/us-gaap/2026}StatementBusinessSegmentsAxis",
                    "{https://example.com/issuer}IndustrialMember",
                ),
            ),
        )
        self.assertIsInstance(inline.source_record, InlineXbrlFact)
        self.assertIsInstance(inline.context, InlineXbrlContext)
        self.assertIsInstance(inline.unit_definition, InlineXbrlUnit)

        native = index.by_source_kind("native_xbrl")[0]
        self.assertEqual(native.raw_value, "1000.0")
        self.assertEqual(native.context_ref, "nctx1")
        self.assertFalse(native.period_forever)
        self.assertEqual(native.unit, "USD")
        self.assertEqual(native.dimensions[0][1], "ex:HardwareMember")
        self.assertEqual(
            native.dimension_identity,
            (
                (
                    "{https://example.com/issuer}ProductAxis",
                    "{https://example.com/issuer}HardwareMember",
                ),
            ),
        )
        self.assertIsInstance(native.source_record, XbrlInstanceFact)
        self.assertIsInstance(native.context, XbrlInstanceContext)
        self.assertIsInstance(native.unit_definition, XbrlInstanceUnit)

    def test_company_facts_duration_keeps_start_and_does_not_set_instant(self):
        original = _company_facts()
        fact = replace(
            original.facts[0],
            start=date(2023, 1, 1),
            end=date(2023, 12, 31),
        )
        collection = replace(original, facts=(fact,))
        evidence = index_sec_financial_evidence(
            company_facts=collection
        ).by_source_kind("company_facts")[0]
        self.assertEqual(evidence.period_start, "2023-01-01")
        self.assertEqual(evidence.period_end, "2023-12-31")
        self.assertIsNone(evidence.period_instant)

    def test_unresolved_dimensions_do_not_get_canonical_identity(self):
        original = _inline()
        document = original.documents[0]
        dimension = replace(
            document.data.contexts[0].dimensions[0], member_expanded=None
        )
        context = replace(document.data.contexts[0], dimensions=(dimension,))
        collection = replace(
            original,
            documents=(
                replace(
                    document,
                    data=replace(document.data, contexts=(context,)),
                ),
            ),
        )
        evidence = index_sec_financial_evidence(
            inline_xbrl=collection
        ).by_source_kind("inline_xbrl")[0]
        self.assertIsNone(evidence.dimension_identity)

    def test_context_without_dimensions_has_known_empty_identity(self):
        original = _inline()
        document = original.documents[0]
        context = replace(document.data.contexts[0], dimensions=())
        collection = replace(
            original,
            documents=(
                replace(
                    document,
                    data=replace(document.data, contexts=(context,)),
                ),
            ),
        )
        evidence = index_sec_financial_evidence(
            inline_xbrl=collection
        ).by_source_kind("inline_xbrl")[0]
        self.assertEqual(evidence.dimension_identity, ())

    def test_forever_period_is_preserved_in_unified_evidence(self):
        original = _inline()
        document = original.documents[0]
        context = replace(
            document.data.contexts[0],
            period_start=None,
            period_end=None,
            period_instant=None,
            period_forever=True,
        )
        collection = replace(
            original,
            documents=(
                replace(
                    document,
                    data=replace(document.data, contexts=(context,)),
                ),
            ),
        )
        index = index_sec_financial_evidence(inline_xbrl=collection)
        evidence = index.by_source_kind("inline_xbrl")[0]
        self.assertTrue(evidence.period_forever)
        self.assertIsNone(evidence.period_start)
        self.assertIsNone(evidence.period_end)
        self.assertIsNone(evidence.period_instant)

    def test_unresolved_xbrl_contexts_remain_unknown_and_warn(self):
        original = _inline()
        document = original.documents[0]
        fact = replace(document.data.facts[0], context_ref="missing-context")
        collection = replace(
            original,
            documents=(
                replace(
                    document,
                    data=replace(document.data, facts=(fact,)),
                ),
            ),
        )
        index = index_sec_financial_evidence(inline_xbrl=collection)
        evidence = index.evidence[0]
        self.assertIsNone(evidence.context)
        self.assertIsNone(evidence.period_start)
        self.assertIsNone(evidence.period_end)
        self.assertEqual(evidence.context_ref, "missing-context")
        self.assertTrue(
            any(
                "period/dimensional context is unknown" in warning
                for warning in index.warnings
            )
        )

    def test_unresolved_xbrl_units_remain_unknown_and_warn(self):
        original = _inline()
        document = original.documents[0]
        fact = replace(document.data.facts[0], unit_ref="missing-unit")
        collection = replace(
            original,
            documents=(
                replace(
                    document,
                    data=replace(document.data, facts=(fact,)),
                ),
            ),
        )
        index = index_sec_financial_evidence(inline_xbrl=collection)
        evidence = index.evidence[0]
        self.assertIsNone(evidence.unit)
        self.assertIsNone(evidence.unit_definition)
        self.assertEqual(evidence.unit_ref, "missing-unit")
        self.assertTrue(
            any(
                "unit comparability is unknown" in warning
                for warning in index.warnings
            )
        )

    def test_xbrl_unit_without_resolved_measure_qname_is_not_comparable(self):
        original = _inline()
        document = original.documents[0]
        unit = replace(document.data.units[0], measures_expanded=(None,))
        collection = replace(
            original,
            documents=(
                replace(
                    document,
                    data=replace(document.data, units=(unit,)),
                ),
            ),
        )
        index = index_sec_financial_evidence(inline_xbrl=collection)
        evidence = index.evidence[0]
        self.assertIsNone(evidence.unit)
        self.assertIs(evidence.unit_definition, unit)
        self.assertTrue(
            any(
                "unit comparability is unknown" in warning
                for warning in index.warnings
            )
        )

    def test_keeps_duplicate_source_observations_and_accession_lookup(self):
        original = _company_facts()
        facts = SecFinancials(
            issuer=original.issuer,
            filings=original.filings,
            facts=(*original.facts, original.facts[0]),
            normalized=(),
            sources=original.sources,
            warnings=(),
        )
        index = index_sec_financial_evidence(company_facts=facts)
        self.assertEqual(index.evidence_count, 2)
        self.assertEqual(
            len(index.by_accession("0000000123-24-000001")),
            2,
        )
        self.assertNotEqual(
            index.evidence[0].evidence_id,
            index.evidence[1].evidence_id,
        )

    def test_native_xbrl_evidence_ids_do_not_depend_on_fact_order(self):
        original = _native()
        document = original.documents[0]
        second = replace(
            document.data.facts[0],
            fact_key="fact-2",
            id="nf2",
            raw_value="2000",
            decimal_value=Decimal("2000"),
        )
        facts = (document.data.facts[0], second)
        forward = replace(
            original,
            documents=(
                replace(
                    document,
                    data=replace(document.data, facts=facts),
                ),
            ),
        )
        reversed_order = replace(
            original,
            documents=(
                replace(
                    document,
                    data=replace(document.data, facts=tuple(reversed(facts))),
                ),
            ),
        )

        first_index = index_sec_financial_evidence(native_xbrl=forward)
        second_index = index_sec_financial_evidence(native_xbrl=reversed_order)
        first_ids = {
            item.source_record.fact_key: item.evidence_id
            for item in first_index.evidence
        }
        second_ids = {
            item.source_record.fact_key: item.evidence_id
            for item in second_index.evidence
        }
        self.assertEqual(first_ids, second_ids)

    def test_evidence_ids_do_not_depend_on_source_fact_order(self):
        original = _company_facts()
        second = replace(
            original.facts[0],
            tag="Liabilities",
            label="Liabilities",
            value=Decimal("400"),
        )
        forward = SecFinancials(
            issuer=original.issuer,
            filings=original.filings,
            facts=(original.facts[0], second),
            normalized=(),
            sources=original.sources,
            warnings=(),
        )
        reversed_order = SecFinancials(
            issuer=original.issuer,
            filings=original.filings,
            facts=(second, original.facts[0]),
            normalized=(),
            sources=original.sources,
            warnings=(),
        )
        first_index = index_sec_financial_evidence(company_facts=forward)
        second_index = index_sec_financial_evidence(
            company_facts=reversed_order
        )
        first_ids = {
            item.raw_value: item.evidence_id for item in first_index.evidence
        }
        second_ids = {
            item.raw_value: item.evidence_id for item in second_index.evidence
        }
        self.assertEqual(first_ids, second_ids)

    def test_rejects_mixed_issuer_sources(self):
        other = SecFinancials(
            issuer=SecIssuer("0000000999", "Other Corp"),
            filings=(),
            facts=(),
            normalized=(),
            sources=(),
            warnings=(),
        )
        other_notes = SecResearchInputIndex(
            issuer_cik="999",
            issuer_name="Other Corp",
            facts=(),
            warnings=(),
        )
        with self.assertRaisesRegex(ValueError, "same issuer CIK"):
            index_sec_financial_evidence(
                company_facts=_company_facts(),
                financial_statement_notes=other_notes,
            )
        with self.assertRaisesRegex(ValueError, "same issuer CIK"):
            index_sec_financial_evidence(
                company_facts=other,
                inline_xbrl=_inline(),
            )

    def test_requires_source_and_reports_empty_collections(self):
        with self.assertRaisesRegex(ValueError, "at least one"):
            index_sec_financial_evidence()
        empty = SecFinancials(
            issuer=SecIssuer("0000000123", "Example Corp"),
            filings=(),
            facts=(),
            normalized=(),
            sources=(),
            warnings=(),
        )
        index = index_sec_financial_evidence(company_facts=empty)
        self.assertEqual(index.evidence, ())
        self.assertTrue(
            any(
                "contained no financial fact observations" in item
                for item in index.warnings
            )
        )

    def test_warns_when_company_facts_have_no_response_source(self):
        original = _company_facts()
        without_source = SecFinancials(
            issuer=original.issuer,
            filings=original.filings,
            facts=original.facts,
            normalized=(),
            sources=(),
            warnings=(),
        )
        index = index_sec_financial_evidence(company_facts=without_source)
        self.assertTrue(
            any("provenance is unavailable" in item for item in index.warnings)
        )


if __name__ == "__main__":
    unittest.main()
