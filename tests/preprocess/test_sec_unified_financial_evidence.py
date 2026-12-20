"""Offline tests for unified SEC financial evidence indexing."""

import unittest
from datetime import date
from decimal import Decimal

from quantmind.preprocess.sec_edgar import (
    SecFact,
    SecFinancials,
    SecFiling,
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
    return SecSource(url, "a" * 64, "2026-12-20T00:00:00+00:00")


def _filing() -> SecFiling:
    return SecFiling(
        "0000000123",
        "0000000123-24-000001",
        "10-K",
        date(2024, 2, 15),
        date(2023, 12, 31),
        "annual.htm",
    )


def _company_facts() -> SecFinancials:
    fact = SecFact(
        "0000000123", "us-gaap", "Assets", "Assets", Decimal("1000.000"),
        "USD", None, date(2023, 12, 31), "0000000123-24-000001", "10-K",
        date(2024, 2, 15), 2023, "FY", "CY2023",
    )
    return SecFinancials(
        SecIssuer("0000000123", "Example Corp"),
        (_filing(),),
        (fact,),
        (),
        (_source("https://data.sec.gov/api/xbrl/companyfacts/CIK0000000123.json"),),
        ("company facts warning",),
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
        "0000000123", "Example Corp", (item,), ("notes warning",)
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
                "us-gaap:StatementBusinessSegmentsAxis",
                "ex:IndustrialMember",
                "explicit",
                "segment",
            ),
        ),
    )
    unit = InlineXbrlUnit("u1", ("iso4217:USD",), (), ())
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
        SecIssuer("0000000123", "Example Corp"),
        (SecInlineXbrlDocument(
            _filing(),
            InlineXbrlData((context,), (unit,), (fact,), ()),
            _source("https://www.sec.gov/Archives/edgar/data/123/annual.htm"),
        ),),
        (),
        ("inline warning",),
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
                "ex:ProductAxis", None, "ex:HardwareMember", None,
                "explicit", "segment", None, (),
            ),
        ),
        additional_content=(),
        segment_xml=None,
        scenario_xml=None,
        attributes=(),
        serialized_xml="<context/>",
    )
    unit = XbrlInstanceUnit(
        "nu1", ("iso4217:USD",), (None,), (), (), (), (), (), "<unit/>"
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
        SecIssuer("0000000123", "Example Corp"),
        (SecXbrlInstanceDocument(
            _filing(),
            "example.xbrl",
            data,
            _source("https://www.sec.gov/Archives/edgar/data/123/example.xbrl"),
        ),),
        (),
        ("native warning",),
    )


class SecUnifiedFinancialEvidenceTests(unittest.TestCase):
    def test_unifies_all_four_source_families_and_retains_source_objects(self):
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
            "company facts warning", "notes warning",
            "inline warning", "native warning",
        ):
            self.assertIn(warning, index.warnings)

        company = index.by_source_kind("company_facts")[0]
        self.assertEqual(company.raw_value, "1000.000")
        self.assertEqual(company.report_date, "2023-12-31")
        self.assertIn("companyfacts", company.source.url)
        self.assertIsInstance(company.source_record, SecFact)

        notes = index.by_source_kind("financial_statement_notes")[0]
        self.assertEqual(notes.raw_value, "123456.7800")
        self.assertEqual(notes.source.retrieved_at, "2026-12-20T00:00:00+00:00")
        self.assertIsInstance(notes.source_record, SecResearchInput)

        inline = index.by_source_kind("inline_xbrl")[0]
        self.assertEqual(inline.raw_value, "1,000")
        self.assertEqual(inline.context_ref, "ctx1")
        self.assertEqual(
            inline.dimensions[0],
            (
                "us-gaap:StatementBusinessSegmentsAxis",
                "ex:IndustrialMember",
                "explicit",
            ),
        )
        self.assertIsInstance(inline.source_record, InlineXbrlFact)
        self.assertIsInstance(inline.context, InlineXbrlContext)
        self.assertIsInstance(inline.unit_definition, InlineXbrlUnit)

        native = index.by_source_kind("native_xbrl")[0]
        self.assertEqual(native.raw_value, "1000.0")
        self.assertEqual(native.context_ref, "nctx1")
        self.assertEqual(native.dimensions[0][1], "ex:HardwareMember")
        self.assertIsInstance(native.source_record, XbrlInstanceFact)
        self.assertIsInstance(native.context, XbrlInstanceContext)
        self.assertIsInstance(native.unit_definition, XbrlInstanceUnit)

    def test_keeps_duplicate_source_observations_and_accession_lookup(self):
        original = _company_facts()
        facts = SecFinancials(
            original.issuer,
            original.filings,
            (*original.facts, original.facts[0]),
            (),
            original.sources,
            (),
        )
        index = index_sec_financial_evidence(company_facts=facts)
        self.assertEqual(index.evidence_count, 2)
        self.assertEqual(
            len(index.by_accession("0000000123-24-000001")), 2
        )
        self.assertNotEqual(
            index.evidence[0].evidence_id, index.evidence[1].evidence_id
        )

    def test_rejects_mixed_issuer_sources(self):
        other = SecFinancials(
            SecIssuer("0000000999", "Other Corp"), (), (), (), (), ()
        )
        with self.assertRaisesRegex(ValueError, "same issuer CIK"):
            index_sec_financial_evidence(
                company_facts=_company_facts(),
                financial_statement_notes=SecResearchInputIndex(
                    "999", "Other Corp", (), ()
                ),
            )
        with self.assertRaisesRegex(ValueError, "same issuer CIK"):
            index_sec_financial_evidence(
                company_facts=other, inline_xbrl=_inline()
            )

    def test_requires_source_and_reports_empty_collections(self):
        with self.assertRaisesRegex(ValueError, "at least one"):
            index_sec_financial_evidence()
        empty = SecFinancials(
            SecIssuer("0000000123", "Example Corp"), (), (), (), (), ()
        )
        index = index_sec_financial_evidence(company_facts=empty)
        self.assertEqual(index.evidence, ())
        self.assertTrue(
            any("contained no financial fact observations" in item for item in index.warnings)
        )
        self.assertTrue(
            any("provenance is unavailable" in item for item in index.warnings)
        )


if __name__ == "__main__":
    unittest.main()
