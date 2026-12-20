"""Offline tests for SEC capital-structure and risk evidence discovery."""

import unittest
from datetime import date
from decimal import Decimal

from quantmind.preprocess.sec_edgar import SecFact, SecSource
from quantmind.preprocess.sec_filing_narratives import (
    SecFilingNarrativeIndex,
    SecFilingNarrativeSection,
)
from quantmind.preprocess.sec_unified_financial_evidence import (
    SecFinancialEvidence,
    SecUnifiedFinancialEvidenceIndex,
)
from quantmind.preprocess.sec_capital_structure_risk import (
    index_sec_capital_structure_risk,
)


def _financial_evidence(
    *,
    concept: str = "LongTermDebtCurrent",
    label: str = "Current portion of long-term debt",
    accession: str = "0000000123-24-000001",
    cik: str = "0000000123",
) -> SecFinancialEvidence:
    source = SecSource(
        url="https://www.sec.gov/Archives/edgar/data/123/annual.htm",
        sha256="a" * 64,
        retrieved_at="2026-12-20T00:00:00+00:00",
    )
    return SecFinancialEvidence(
        evidence_id=f"company_facts:{accession}:000001",
        source_kind="company_facts",
        issuer_cik=cik,
        issuer_name="Example Corp",
        accession_number=accession,
        form="10-K",
        filing_date="2024-02-15",
        report_date="2023-12-31",
        fiscal_year=2023,
        fiscal_period="FY",
        source_filename=None,
        taxonomy="us-gaap",
        concept=concept,
        concept_label=label,
        raw_value="123000000",
        unit="USD",
        period_start=None,
        period_end="2023-12-31",
        period_instant=None,
        context_ref=None,
        unit_ref=None,
        decimals=None,
        precision=None,
        dimension_segments=None,
        dimensions=(),
        source=source,
        source_record=SecFact(
            cik=cik,
            taxonomy="us-gaap",
            tag=concept,
            label=label,
            value=Decimal("123000000"),
            unit="USD",
            start=None,
            end=date(2023, 12, 31),
            accession_number=accession,
            form="10-K",
            filed=date(2024, 2, 15),
            fiscal_year=2023,
            fiscal_period="FY",
            frame="CY2023",
        ),
    )


def _narrative(
    *,
    heading: str = "Liquidity and Debt",
    text: str = (
        "The company has scheduled debt maturities and a revolving credit "
        "facility. The agreement contains leverage covenants. Operating "
        "lease liabilities are disclosed in the notes."
    ),
    accession: str = "0000000123-24-000001",
    cik: str = "0000000123",
) -> SecFilingNarrativeSection:
    return SecFilingNarrativeSection(
        accession_number=accession,
        issuer_cik=cik,
        issuer_name="Example Corp",
        form="10-K",
        filing_date=date(2024, 2, 15),
        report_date=date(2023, 12, 31),
        primary_document="annual.htm",
        filename="annual.htm",
        is_primary=True,
        content_type="text/html",
        extraction_status="html_extracted",
        section_order=1,
        section_id="liquidity-and-debt-0001",
        heading=heading,
        heading_kind="sec_item",
        heading_level=2,
        heading_path=("Part II", "Item 7", heading),
        line_start=30,
        line_end=48,
        text=text,
        topics=("debt_and_liquidity",),
        matched_terms=("debt maturity", "liquidity"),
        source_url="https://www.sec.gov/Archives/edgar/data/123/annual.htm",
        source_sha256="b" * 64,
        source_retrieved_at="2026-12-20T00:00:00+00:00",
    )


class SecCapitalStructureRiskTests(unittest.TestCase):
    def test_builds_multi_label_leads_from_narratives_and_financial_facts(self):
        financial = SecUnifiedFinancialEvidenceIndex(
            issuer_cik="0000000123",
            issuer_name="Example Corp",
            evidence=(_financial_evidence(),),
            warnings=("financial source warning",),
        )
        narratives = SecFilingNarrativeIndex(
            issuer_cik="0000000123",
            issuer_name="Example Corp",
            source_document_count=1,
            sections=(_narrative(),),
            warnings=("narrative source warning",),
        )
        index = index_sec_capital_structure_risk(
            financial_evidence=financial,
            filing_narratives=narratives,
        )

        self.assertEqual(index.issuer_cik, "0000000123")
        self.assertIn("financial source warning", index.warnings)
        self.assertIn("narrative source warning", index.warnings)
        self.assertTrue(index.by_category("debt_maturities"))
        self.assertTrue(index.by_category("liquidity_and_credit"))
        self.assertTrue(index.by_category("covenants_and_restrictions"))
        self.assertTrue(index.by_category("leases"))

        fact_lead = next(
            item
            for item in index.leads
            if item.source_kind == "financial_fact"
        )
        self.assertEqual(fact_lead.raw_value, "123000000")
        self.assertEqual(fact_lead.source_url, _financial_evidence().source.url)
        self.assertIs(fact_lead.source_record, financial.evidence[0])
        self.assertIn("long term debt", fact_lead.matched_terms)

        lease_lead = index.by_category("leases")[0]
        self.assertEqual(lease_lead.source_kind, "filing_narrative")
        self.assertEqual(lease_lead.line_start, 30)
        self.assertEqual(lease_lead.line_end, 48)
        self.assertEqual(lease_lead.source_sha256, "b" * 64)
        self.assertIs(lease_lead.source_record, narratives.sections[0])

    def test_classifies_structured_concepts_without_using_raw_values(self):
        preferred = _financial_evidence(
            concept="ConvertiblePreferredStock",
            label="Convertible preferred stock",
        )
        equity = _financial_evidence(
            concept="ShareBasedCompensationArrangementByShareBasedPaymentAwardEquityInstrumentsOtherThanOptionsOutstandingNumber",
            label="Unvested restricted stock units and outstanding awards",
        )
        evidence = SecUnifiedFinancialEvidenceIndex(
            "0000000123", "Example Corp", (preferred, equity), ()
        )
        index = index_sec_capital_structure_risk(financial_evidence=evidence)
        self.assertTrue(index.by_category("preferred_and_convertible_claims"))
        self.assertTrue(index.by_category("equity_dilution"))

    def test_propagates_empty_index_warning_and_does_not_infer_absence(self):
        empty = SecUnifiedFinancialEvidenceIndex(
            "0000000123", "Example Corp", (), ("input warning",)
        )
        index = index_sec_capital_structure_risk(financial_evidence=empty)
        self.assertEqual(index.leads, ())
        self.assertIn("input warning", index.warnings)
        self.assertTrue(any("does not establish" in warning for warning in index.warnings))

    def test_rejects_mixed_issuer_indexes_and_requires_input(self):
        with self.assertRaisesRegex(ValueError, "at least one"):
            index_sec_capital_structure_risk()
        financial = SecUnifiedFinancialEvidenceIndex(
            "0000000123", "Example Corp", (), ()
        )
        narratives = SecFilingNarrativeIndex(
            "999", "Other Corp", 0, (), ()
        )
        with self.assertRaisesRegex(ValueError, "same issuer CIK"):
            index_sec_capital_structure_risk(
                financial_evidence=financial,
                filing_narratives=narratives,
            )

    def test_preserves_multiple_category_hits_as_separate_leads(self):
        section = _narrative(
            heading="Critical audit matters and liquidity",
            text=(
                "This section describes a going concern paragraph, a material "
                "weakness in internal control over financial reporting, and "
                "available liquidity under a credit facility."
            ),
        )
        narrative_index = SecFilingNarrativeIndex(
            "0000000123", "Example Corp", 1, (section,), ()
        )
        index = index_sec_capital_structure_risk(
            filing_narratives=narrative_index
        )
        categories = {item.category for item in index.leads}
        self.assertIn("audit_and_internal_controls", categories)
        self.assertIn("liquidity_and_credit", categories)
        self.assertGreaterEqual(
            len({item.lead_id for item in index.leads}),
            len(categories),
        )


if __name__ == "__main__":
    unittest.main()
