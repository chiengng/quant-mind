"""Offline tests for SEC filing table and footnote indexing."""

import unittest
from datetime import date

from quantmind.preprocess.sec_edgar import (
    SecFiling,
    SecFilingArchive,
    SecFilingArchiveArtifact,
    SecFilingArchiveCollection,
    SecIssuer,
    SecSource,
)
from quantmind.preprocess.sec_filing_narratives import (
    SecFilingNarrativeIndex,
    SecFilingNarrativeSection,
)
from quantmind.preprocess.sec_filing_tables import index_sec_filing_tables


def _filing() -> SecFiling:
    return SecFiling(
        cik="0000000123",
        accession_number="0000000123-24-000001",
        form="10-K",
        filing_date=date(2024, 2, 15),
        report_date=date(2023, 12, 31),
        primary_document="annual.htm",
    )


def _source(url: str) -> SecSource:
    return SecSource(
        url=url,
        sha256="a" * 64,
        retrieved_at="2026-12-20T00:00:00+00:00",
    )


def _archive(raw_content: bytes) -> SecFilingArchiveCollection:
    filing = _filing()
    source = _source("https://www.sec.gov/Archives/edgar/data/123/annual.htm")
    artifact = SecFilingArchiveArtifact(
        filing=filing,
        filename="annual.htm",
        declared_size=len(raw_content),
        content_type="text/html",
        content="",
        extraction_status="html_extracted",
        source=source,
        is_primary=True,
        raw_content=raw_content,
    )
    document = SecFilingArchive(
        filing=filing,
        manifest_source=_source(
            "https://www.sec.gov/Archives/edgar/data/123/index.json"
        ),
        listed_file_count=1,
        downloaded_bytes=len(raw_content),
        artifacts=(artifact,),
        warnings=(),
    )
    return SecFilingArchiveCollection(
        issuer=SecIssuer("0000000123", "Example Corp"),
        documents=(document,),
        sources=(source,),
        warnings=(),
    )


def _section(
    text: str,
    *,
    accession: str = "0000000123-24-000001",
    filename: str = "annual.htm",
) -> SecFilingNarrativeSection:
    return SecFilingNarrativeSection(
        accession_number=accession,
        issuer_cik="0000000123",
        issuer_name="Example Corp",
        form="10-K",
        filing_date=date(2024, 2, 15),
        report_date=date(2023, 12, 31),
        primary_document="annual.htm",
        filename=filename,
        is_primary=True,
        content_type="text/markdown",
        extraction_status="html_extracted",
        section_order=1,
        section_id="item-7-0001",
        heading="Management Discussion",
        heading_kind="sec_item",
        heading_level=2,
        heading_path=("Part II", "Item 7"),
        line_start=20,
        line_end=60,
        text=text,
        topics=("debt_and_liquidity",),
        matched_terms=(),
        source_url="https://www.sec.gov/Archives/edgar/data/123/annual.htm",
        source_sha256="b" * 64,
        source_retrieved_at="2026-12-20T00:00:00+00:00",
    )


class SecFilingTablesTests(unittest.TestCase):
    def test_extracts_inline_xbrl_footnotes_and_continuations(self):
        raw = b"""<html xmlns:ix="http://www.xbrl.org/2013/inlineXBRL">
<body>
<table id="lease-table">
<tr><th>Lease liability</th><th>Amount</th></tr>
<tr><td>Operating lease</td><td>100 <a href="#ix-footnote-1">1</a></td></tr>
</table>
<ix:footnote id="ix-footnote-1" continuedAt="ix-footnote-1-cont">
The lease amount excludes short-term leases.
</ix:footnote>
<ix:continuation id="ix-footnote-1-cont">
Variable payments are also excluded.
</ix:continuation>
</body>
</html>"""
        index = index_sec_filing_tables(filing_archive=_archive(raw))

        self.assertEqual(index.footnote_count, 1)
        footnote = index.footnotes[0]
        self.assertEqual(footnote.footnote_id, "ix-footnote-1")
        self.assertIn("short-term leases", footnote.text)
        self.assertIn("Variable payments", footnote.text)
        self.assertEqual(
            index.tables[0].rows[1].cells[1].references,
            ("ix-footnote-1",),
        )

    def test_missing_inline_xbrl_continuation_is_reported_as_incomplete(self):
        raw = b"""<html xmlns:ix="http://www.xbrl.org/2013/inlineXBRL">
<body>
<ix:footnote id="ix-footnote-2" continuedAt="missing-continuation">
The first part of the footnote.
</ix:footnote>
</body>
</html>"""
        index = index_sec_filing_tables(filing_archive=_archive(raw))

        self.assertEqual(index.footnote_count, 1)
        self.assertTrue(
            any("continuation" in warning for warning in index.warnings)
        )
        self.assertTrue(
            any(
                "incomplete" in warning
                for warning in index.footnotes[0].warnings
            )
        )

    def test_extracts_inline_xbrl_footnotes_from_narrative_html_fragments(self):
        section = _section(
            "<table><tr><th>Debt</th><th>Amount</th></tr>"
            '<tr><td>Notes</td><td>100 <a href="#ix-note">1</a></td></tr></table>'
            '<ix:footnote xmlns:ix="http://www.xbrl.org/2013/inlineXBRL" '
            'id="ix-note">Debt includes accrued interest.</ix:footnote>'
        )
        index = index_sec_filing_tables(
            filing_narratives=SecFilingNarrativeIndex(
                "0000000123", "Example Corp", 1, (section,), ()
            )
        )

        self.assertEqual(index.footnote_count, 1)
        self.assertEqual(index.footnotes[0].footnote_id, "ix-note")
        self.assertIn("accrued interest", index.footnotes[0].text)
        self.assertEqual(
            index.footnotes[0].source_line_start,
            section.line_start,
        )

    def test_extracts_original_html_tables_cells_locators_and_footnotes(self):
        raw = b"""<html>
<body>
<table id="debt-maturities">
<caption>Debt maturity schedule</caption>
<thead>
<tr><th rowspan="2">Year</th><th colspan="2">Principal</th></tr>
<tr><th>USD</th><th>Shares</th></tr>
</thead>
<tbody><tr><td>2025</td><td>100 <a href="#ftn1">1</a></td><td>200</td></tr></tbody>
</table>
<div id="ftn1" class="footnote">1 The amount excludes unamortized discount.</div>
</body>
</html>"""
        archive = _archive(raw)
        index = index_sec_filing_tables(filing_archive=archive)

        self.assertEqual(index.table_count, 1)
        self.assertEqual(index.footnote_count, 1)
        table = index.tables[0]
        self.assertEqual(table.source_format, "html")
        self.assertEqual(table.element_id, "debt-maturities")
        self.assertEqual(table.caption, "Debt maturity schedule")
        self.assertEqual(table.rows[0].cells[0].cell_type, "header")
        self.assertEqual(table.rows[0].cells[0].row_span, 2)
        self.assertEqual(table.rows[0].cells[0].column_start, 0)
        self.assertEqual(table.rows[0].cells[1].column_span, 2)
        self.assertEqual(table.rows[0].cells[1].column_start, 1)
        self.assertEqual(table.rows[1].cells[0].column_start, 1)
        self.assertEqual(table.rows[1].cells[1].column_start, 2)
        self.assertEqual(table.rows[2].cells[1].text, "100 1")
        self.assertEqual(table.rows[2].cells[1].column_start, 1)
        self.assertEqual(table.rows[2].cells[1].references, ("ftn1",))
        self.assertIsNotNone(table.source_line_start)
        self.assertEqual(table.source_sha256, "a" * 64)
        self.assertIs(table.source_record, archive.documents[0].artifacts[0])

        footnote = index.footnotes[0]
        self.assertEqual(footnote.footnote_id, "ftn1")
        self.assertIn("unamortized discount", footnote.text)
        self.assertIs(footnote.source_record, archive.documents[0].artifacts[0])

    def test_malformed_html_cell_spans_default_to_one(self):
        raw = b'<html><body><table><tr><th rowspan="bad" colspan="0">Header</th></tr></table></body></html>'
        table = index_sec_filing_tables(filing_archive=_archive(raw)).tables[0]
        cell = table.rows[0].cells[0]
        self.assertEqual(cell.row_span, 1)
        self.assertEqual(cell.column_span, 1)

    def test_extracts_markdown_tables_and_footnote_definitions(self):
        section = _section(
            "Table 2. Lease commitments\n"
            "| Year | Payments |\n"
            "| --- | ---: |\n"
            "| 2025 | 100 [^lease1] |\n"
            "| 2026 | 80 |\n"
            "\n"
            "[^lease1]: Includes variable lease payments."
        )
        index = index_sec_filing_tables(
            filing_narratives=SecFilingNarrativeIndex(
                "0000000123", "Example Corp", 1, (section,), ()
            )
        )
        self.assertEqual(index.table_count, 1)
        self.assertEqual(index.footnote_count, 1)
        table = index.tables[0]
        self.assertEqual(table.source_format, "markdown")
        self.assertEqual(table.caption, "Table 2. Lease commitments")
        self.assertEqual(table.rows[0].cells[1].text, "Payments")
        self.assertEqual(table.rows[1].cells[1].references, ("lease1",))
        self.assertEqual(table.source_line_start, 21)
        self.assertEqual(index.footnotes[0].footnote_id, "lease1")
        self.assertEqual(
            index.footnotes[0].text,
            "Includes variable lease payments.",
        )

    def test_archive_representation_prevents_duplicate_narrative_tables(self):
        raw = b"<html><body><table><tr><th>A</th></tr><tr><td>B</td></tr></table></body></html>"
        archive = _archive(raw)
        narrative = SecFilingNarrativeIndex(
            "0000000123",
            "Example Corp",
            1,
            (_section("| A |\n| --- |\n| B |"),),
            (),
        )
        index = index_sec_filing_tables(
            filing_archive=archive,
            filing_narratives=narrative,
        )
        self.assertEqual(index.table_count, 1)
        self.assertEqual(index.tables[0].source_format, "html")

    def test_rejects_mixed_issuer_inputs_and_invalid_bounds(self):
        narrative = SecFilingNarrativeIndex(
            "0000000999", "Other Corp", 0, (), ()
        )
        archive = _archive(b"<html><body>No tables</body></html>")
        with self.assertRaisesRegex(ValueError, "same issuer CIK"):
            index_sec_filing_tables(
                filing_archive=archive,
                filing_narratives=narrative,
            )
        with self.assertRaisesRegex(ValueError, "max_tables"):
            index_sec_filing_tables(
                filing_archive=archive,
                max_tables=0,
            )
        with self.assertRaisesRegex(ValueError, "at least one"):
            index_sec_filing_tables()

    def test_applies_row_and_cell_limits_with_warnings(self):
        section = _section(
            "| A | B | C |\n"
            "| --- | --- | --- |\n"
            "| 1 | two | three |\n"
            "| 2 | four | five |"
        )
        index = index_sec_filing_tables(
            filing_narratives=SecFilingNarrativeIndex(
                "0000000123", "Example Corp", 1, (section,), ()
            ),
            max_rows_per_table=2,
            max_cells_per_row=2,
            max_cell_chars=2,
        )
        self.assertEqual(index.table_count, 1)
        self.assertEqual(index.tables[0].row_count, 2)
        self.assertEqual(index.tables[0].cell_count, 4)
        self.assertTrue(index.tables[0].truncated)
        self.assertTrue(any("truncated" in item for item in index.warnings))

    def test_html_footnote_definition_is_found_by_cell_reference_id(self):
        raw = b"<html><body><table><tr><th>Item</th><th>Amount</th></tr><tr><td>Lease liability</td><td>100 <a href='#lease-note'>1</a></td></tr></table><div id='lease-note'>Includes renewal options.</div></body></html>"
        index = index_sec_filing_tables(filing_archive=_archive(raw))
        self.assertEqual(index.table_count, 1)
        self.assertEqual(index.footnote_count, 1)
        self.assertEqual(index.footnotes[0].footnote_id, "lease-note")
        self.assertIn("renewal options", index.footnotes[0].text)
        self.assertEqual(
            index.tables[0].rows[1].cells[1].references, ("lease-note",)
        )

    def test_html_fragment_narrative_retains_referenced_footnote(self):
        section = _section(
            "<table><tr><th>Item</th><th>Amount</th></tr>"
            "<tr><td>Lease liability</td><td>100 "
            "<a href='#custom-note'>1</a></td></tr></table>"
            "<div id='custom-note'>Includes renewal options.</div>"
        )
        index = index_sec_filing_tables(
            filing_narratives=SecFilingNarrativeIndex(
                "0000000123", "Example Corp", 1, (section,), ()
            )
        )
        self.assertEqual(index.table_count, 1)
        self.assertEqual(index.footnote_count, 1)
        self.assertEqual(index.footnotes[0].footnote_id, "custom-note")
        self.assertEqual(index.footnotes[0].source_format, "html_fragment")


if __name__ == "__main__":
    unittest.main()
