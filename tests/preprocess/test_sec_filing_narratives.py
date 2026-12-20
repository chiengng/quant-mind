"""Offline tests for SEC narrative filing section indexing."""

import unittest
from datetime import date

from quantmind.preprocess.sec_edgar import (
    SecFiling,
    SecFilingArchive,
    SecFilingArchiveArtifact,
    SecFilingArchiveCollection,
    SecFilingDocument,
    SecFilingDocuments,
    SecIssuer,
    SecSource,
)
from quantmind.preprocess.sec_filing_narratives import (
    index_sec_filing_narratives,
)


def _source(name: str = "annual.htm") -> SecSource:
    """Return stable source provenance for the fixture."""
    return SecSource(
        url=f"https://www.sec.gov/Archives/edgar/data/123/{name}",
        sha256="a" * 64,
        retrieved_at="2026-12-20T00:00:00+00:00",
    )


def _filing(
    *,
    form: str = "10-K",
    primary_document: str = "annual.htm",
) -> SecFiling:
    """Return filing metadata shared by the test collections."""
    return SecFiling(
        cik="0000000123",
        accession_number="0000000123-24-000001",
        form=form,
        filing_date=date(2024, 2, 15),
        report_date=date(2023, 12, 31),
        primary_document=primary_document,
        primary_doc_description="Annual report",
    )


def _issuer() -> SecIssuer:
    return SecIssuer(cik="0000000123", name="Example Corporation")


class SecFilingNarrativeIndexTests(unittest.TestCase):
    def test_splits_sec_item_headings_and_attaches_provenance(self):
        content = """# Annual Report
## Part I
### Item 1. Business
We provide industrial software and equipment to long-term customers.
Our products compete on reliability and service.
### Item 1A. Risk Factors
Our operations face risk factors, litigation and environmental exposure.
## Part II
### Item 7. Management's Discussion and Analysis
Revenue increased while operating costs and capital spending changed.
"""
        document = SecFilingDocument(
            filing=_filing(),
            content=content,
            content_type="text/html",
            source=_source(),
        )
        result = index_sec_filing_narratives(
            SecFilingDocuments(
                issuer=_issuer(),
                documents=(document,),
                sources=(_source(),),
                warnings=(),
            )
        )

        self.assertEqual(result.source_document_count, 1)
        self.assertEqual(len(result.sections), 6)
        business = next(
            section
            for section in result.sections
            if section.heading == "Item 1. Business"
        )
        self.assertEqual(business.heading_kind, "sec_item")
        self.assertEqual(
            business.heading_path,
            ("Annual Report", "Part I", "Item 1. Business"),
        )
        self.assertEqual(business.issuer_name, "Example Corporation")
        self.assertEqual(business.accession_number, "0000000123-24-000001")
        self.assertEqual(business.source_url, _source().url)
        self.assertEqual(business.source_sha256, "a" * 64)
        self.assertEqual(business.source_retrieved_at, _source().retrieved_at)
        self.assertGreaterEqual(business.line_start, 4)
        self.assertIn("industrial software", business.text)
        self.assertIn("business_and_competition", business.topics)

        risk = next(
            section
            for section in result.sections
            if section.heading == "Item 1A. Risk Factors"
        )
        self.assertIn("risk_and_contingencies", risk.topics)
        self.assertIn("legal_and_regulatory", risk.topics)
        self.assertIn("environment_and_safety", risk.topics)

        mda = next(
            section
            for section in result.sections
            if section.heading.startswith("Item 7.")
        )
        self.assertIn("operating_performance", mda.topics)
        self.assertIn("capital_allocation_and_reinvestment", mda.topics)

    def test_recognizes_proxy_headings_and_management_topics(self):
        content = """# DEF 14A
## Corporate Governance
The board oversees risk and has an independent audit committee.
## Compensation Discussion and Analysis
The compensation committee uses performance shares and annual bonuses.
## Security Ownership of Certain Beneficial Owners and Management
This table reports beneficial ownership and voting power.
"""
        document = SecFilingDocument(
            filing=_filing(form="DEF 14A", primary_document="proxy.htm"),
            content=content,
            content_type="text/html",
            source=_source("proxy.htm"),
        )
        result = index_sec_filing_narratives(
            SecFilingDocuments(\n                _issuer(), (document,), (_source("proxy.htm"),), ()\n            )
        )

        governance = next(
            section
            for section in result.sections
            if section.heading == "Corporate Governance"
        )
        self.assertIn("management_and_governance", governance.topics)

        compensation = next(
            section
            for section in result.sections
            if section.heading == "Compensation Discussion and Analysis"
        )
        self.assertIn("executive_compensation", compensation.topics)

        ownership = next(
            section
            for section in result.sections
            if section.heading.startswith("Security Ownership")
        )
        self.assertIn("ownership_and_related_parties", ownership.topics)

    def test_unheaded_document_is_retained_as_one_document_section(self):
        content = (
            "The registrant manufactures specialized materials. "
            "Its principal risks include customer concentration."
        )
        document = SecFilingDocument(
            filing=_filing(),
            content=content,
            content_type="text/plain",
            source=_source(),
        )
        result = index_sec_filing_narratives(
            SecFilingDocuments(_issuer(), (document,), (_source(),), ())
        )
        self.assertEqual(len(result.sections), 1)
        section = result.sections[0]
        self.assertEqual(section.heading, "Document text")
        self.assertEqual(section.heading_kind, "document")
        self.assertEqual(section.line_start, 1)
        self.assertEqual(section.line_end, 1)
        self.assertEqual(section.text, content)
        self.assertIn("segments_and_customers", section.topics)

    def test_archive_index_keeps_extracted_exhibits_and_reports_skips(self):
        filing = _filing(form="8-K")
        archive = SecFilingArchive(
            filing=filing,
            manifest_source=_source("index.json"),
            listed_file_count=3,
            downloaded_bytes=500,
            artifacts=(
                SecFilingArchiveArtifact(
                    filing,
                    "ex99.htm",
                    300,
                    "text/html",
                    "## Item 7.01 Regulation FD Disclosure\n"
                    "The issuer issued a public announcement.",
                    "html_extracted",
                    _source("ex99.htm"),
                    False,
                ),
                SecFilingArchiveArtifact(
                    filing,
                    "000000012324000001.txt",
                    100,
                    "text/plain",
                    "Full submission wrapper should not be indexed.",
                    "text_extracted",
                    _source("submission.txt"),
                    False,
                ),
                SecFilingArchiveArtifact(
                    filing,
                    "logo.png",
                    100,
                    "image/png",
                    "",
                    "metadata_only_binary",
                    _source("logo.png"),
                    False,
                ),
            ),
            warnings=("Filing archive was bounded.",),
        )
        result = index_sec_filing_narratives(
            SecFilingArchiveCollection(
                issuer=_issuer(),
                documents=(archive,),
                sources=(_source("index.json"),),
                warnings=(),
            )
        )

        self.assertEqual(result.source_document_count, 1)
        self.assertEqual(len(result.sections), 1)
        section = result.sections[0]
        self.assertEqual(section.filename, "ex99.htm")
        self.assertFalse(section.is_primary)
        self.assertIn("8-K", section.form)
        self.assertIn("material_events_and_disclosures", section.topics)
        self.assertTrue(
            any("logo.png" in warning for warning in result.warnings)
        )
        self.assertIn("Filing archive was bounded.", result.warnings)

    def test_empty_collection_and_wrong_input_are_explicit(self):
        empty = index_sec_filing_narratives(
            SecFilingDocuments(_issuer(), (), (), ())
        )
        self.assertEqual(empty.sections, ())
        self.assertTrue(
            any(
                "No readable SEC narrative documents" in item
                for item in empty.warnings
            )
        )
        with self.assertRaises(TypeError):
            index_sec_filing_narratives(object())  # type: ignore[arg-type]


if __name__ == "__main__":
    unittest.main()
