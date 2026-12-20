"""Offline tests for SEC Greenwald research-input indexing."""

import unittest

from quantmind.preprocess.sec_edgar import SecIssuer, SecSource
from quantmind.preprocess.sec_financial_statement_notes import (
    SecDatasetRow,
    SecFinancialStatementNotesCollection,
    SecFinancialStatementNotesDataset,
    SecFinancialStatementNotesTable,
)
from quantmind.preprocess.sec_research_inputs import (
    index_sec_financial_statement_notes,
)


def _row(**fields: str) -> SecDatasetRow:
    """Build a compact source row using the exact SEC field names."""
    return SecDatasetRow(tuple(fields.items()))


def _collection(*, truncated: bool = False):
    """Build one source-faithful issuer dataset with NUM and TXT rows."""
    source = SecSource(
        url="https://www.sec.gov/files/notes.zip",
        sha256="a" * 64,
        retrieved_at="2026-12-20T00:00:00+00:00",
    )
    tables = (
        SecFinancialStatementNotesTable(
            "sub",
            (
                _row(
                    adsh="0000000123-24-000001",
                    cik="123",
                    name="Example Corp",
                    form="10-K",
                    filed="20240215",
                    period="20231231",
                    fy="2023",
                    fp="FY",
                ),
            ),
        ),
        SecFinancialStatementNotesTable(
            "num",
            (
                _row(
                    adsh="0000000123-24-000001",
                    tag="PropertyPlantAndEquipmentNet",
                    version="us-gaap/2023",
                    ddate="20231231",
                    qtrs="0",
                    uom="USD",
                    dimh="",
                    iprx="1",
                    value="123456789.12345",
                ),
                _row(
                    adsh="0000000123-24-000001",
                    tag="SegmentRevenue",
                    version="example/2023",
                    ddate="20231231",
                    qtrs="4",
                    uom="USD",
                    dimh="dim-1",
                    iprx="2",
                    value="456.0000",
                ),
                _row(
                    adsh="0000000123-24-000001",
                    tag="UnmappedConcept",
                    version="example/2023",
                    ddate="20231231",
                    qtrs="4",
                    uom="USD",
                    dimh="",
                    iprx="1",
                    value="raw-unclassified",
                ),
            ),
            truncated=truncated,
        ),
        SecFinancialStatementNotesTable(
            "txt",
            (
                _row(
                    adsh="0000000123-24-000001",
                    tag="LitigationAndEnvironmentalMatters",
                    version="example/2023",
                    ddate="20231231",
                    qtrs="0",
                    dimh="",
                    iprx="1",
                    value="Text from the as-filed note",
                ),
            ),
        ),
        SecFinancialStatementNotesTable(
            "tag",
            (
                _row(
                    tag="PropertyPlantAndEquipmentNet",
                    version="us-gaap/2023",
                    custom="0",
                    tlabel="Property, plant and equipment, net",
                    doc="Carrying amount of property and equipment.",
                ),
                _row(
                    tag="SegmentRevenue",
                    version="example/2023",
                    custom="1",
                    tlabel="Revenue by operating segment",
                    doc="Revenue reported for each operating segment.",
                ),
                _row(
                    tag="UnmappedConcept",
                    version="example/2023",
                    custom="1",
                    tlabel="Unmapped disclosure",
                    doc="An unusual fact not matched to a discovery topic.",
                ),
                _row(
                    tag="LitigationAndEnvironmentalMatters",
                    version="example/2023",
                    custom="1",
                    tlabel="Litigation and environmental matters",
                    doc="Description of legal and environmental exposures.",
                ),
            ),
        ),
        SecFinancialStatementNotesTable(
            "dim",
            (
                _row(
                    dimh="dim-1",
                    segments="[example:ProductAxis=example:IndustrialMember]",
                ),
            ),
        ),
    )
    dataset = SecFinancialStatementNotesDataset(
        source=source,
        accession_count=1,
        tables=tables,
        warnings=("source warning",),
    )
    return SecFinancialStatementNotesCollection(
        issuer=SecIssuer(cik="0000000123", name="Example Corp"),
        datasets=(dataset,),
        warnings=("collection warning",),
    )


class SecResearchInputIndexTests(unittest.TestCase):
    def test_joins_numeric_text_tag_and_dimension_evidence(self):
        index = index_sec_financial_statement_notes(_collection())
        self.assertEqual(len(index.facts), 4)
        asset = index.facts[0]
        self.assertEqual(asset.tag, "PropertyPlantAndEquipmentNet")
        self.assertEqual(\n            asset.concept_label, "Property, plant and equipment, net"\n        )
        self.assertEqual(asset.raw_value, "123456789.12345")
        self.assertEqual(asset.unit, "USD")
        self.assertEqual(asset.custom_taxonomy, False)
        self.assertIn("asset_base", asset.topics)
        self.assertEqual(\n            asset.source_url, "https://www.sec.gov/files/notes.zip"\n        )
        self.assertEqual(asset.source_sha256, "a" * 64)

        segment = index.facts[1]
        self.assertEqual(segment.raw_value, "456.0000")
        self.assertEqual(
            segment.dimension_segments,
            "[example:ProductAxis=example:IndustrialMember]",
        )
        self.assertIn("franchise_and_growth_evidence", segment.topics)
        self.assertEqual(segment.custom_taxonomy, True)

        text = index.facts[3]
        self.assertEqual(text.table_name, "txt")
        self.assertEqual(text.raw_value, "Text from the as-filed note")
        self.assertIn("risk_and_commitments", text.topics)

    def test_keeps_unclassified_facts_instead_of_dropping_them(self):
        index = index_sec_financial_statement_notes(_collection())
        item = next(\n            fact\n            for fact in index.facts\n            if fact.tag == "UnmappedConcept"\n        )
        self.assertEqual(item.topics, ())
        self.assertEqual(item.raw_value, "raw-unclassified")
        self.assertEqual(index.unclassified_count, 1)

    def test_exposes_topic_counts_and_propagates_truncation_warnings(self):
        index = index_sec_financial_statement_notes(_collection(truncated=True))
        counts = dict(index.topic_counts)
        self.assertGreaterEqual(counts["asset_base"], 1)
        self.assertGreaterEqual(counts["franchise_and_growth_evidence"], 1)
        self.assertGreaterEqual(counts["risk_and_commitments"], 1)
        self.assertIn("collection warning", index.warnings)
        self.assertIn("source warning", index.warnings)
        self.assertTrue(\n            any("NUM was truncated" in item for item in index.warnings)\n        )

    def test_retains_duplicate_as_filed_observations(self):
        collection = _collection()
        dataset = collection.datasets[0]
        num = dataset.table("num")
        self.assertIsNotNone(num)
        duplicated = SecFinancialStatementNotesTable(
            "num",
            (*num.rows, num.rows[0]),
        )
        new_tables = tuple(
            duplicated if table.name == "num" else table
            for table in dataset.tables
        )
        duplicate_dataset = SecFinancialStatementNotesDataset(
            source=dataset.source,
            accession_count=dataset.accession_count,
            tables=new_tables,
            warnings=dataset.warnings,
        )
        duplicate_collection = SecFinancialStatementNotesCollection(
            issuer=collection.issuer,
            datasets=(duplicate_dataset,),
            warnings=collection.warnings,
        )
        index = index_sec_financial_statement_notes(duplicate_collection)
        matching = [
            fact\n            for fact in index.facts\n            if fact.tag == "PropertyPlantAndEquipmentNet"
        ]
        self.assertEqual(len(matching), 2)
        self.assertEqual(matching[0].raw_value, matching[1].raw_value)


if __name__ == "__main__":
    unittest.main()
