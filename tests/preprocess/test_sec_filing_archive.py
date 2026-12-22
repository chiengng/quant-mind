"""Tests for bounded SEC filing archive inventory and artifact extraction."""

import io
import json
import unittest
import zipfile
from datetime import date

import httpx
import respx

from quantmind.preprocess.sec_edgar import SecEdgarClient, SecFiling
from quantmind.preprocess.sec_filing_archive import (
    extract_filing_artifact,
    parse_filing_archive_index,
)

ACCESSION = "0000320193-24-000001"
ACCESSION_FILENAME = "000032019324000001.txt"
BASE = "https://www.sec.gov/Archives/edgar/data/320193/000032019324000001/"
USER_AGENT = "QuantMind archive tests test@example.org"


def _xlsx_fixture() -> bytes:
    output = io.BytesIO()
    with zipfile.ZipFile(output, "w", zipfile.ZIP_DEFLATED) as archive:
        archive.writestr(
            "xl/workbook.xml",
            """<workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"
              xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships">
              <sheets><sheet name="Financials" sheetId="1" r:id="rId1"/></sheets>
            </workbook>""",
        )
        archive.writestr(
            "xl/_rels/workbook.xml.rels",
            """<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
              <Relationship Id="rId1" Target="worksheets/sheet1.xml"
                Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet"/>
            </Relationships>""",
        )
        archive.writestr(
            "xl/worksheets/sheet1.xml",
            """<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">
              <sheetData><row r="1">
                <c r="A1" t="inlineStr"><is><t>Revenue</t></is></c>
                <c r="B1"><v>123.45</v></c>
                <c r="C1"><f>B1*2</f><v>246.9</v></c>
              </row></sheetData>
            </worksheet>""",
        )
    return output.getvalue()


def _zip_fixture() -> bytes:
    output = io.BytesIO()
    with zipfile.ZipFile(output, "w", zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("issuer.xsd", "<schema>custom concepts</schema>")
        archive.writestr(
            "issuer_pre.xml", "<linkbase>presentation arcs</linkbase>"
        )
        archive.writestr("../escape.txt", "must never be extracted")
        archive.writestr("images/chart.png", b"not text")
    return output.getvalue()


class SecFilingArchiveIndexTests(unittest.TestCase):
    def test_parses_safe_entries_and_ignores_index_and_unsafe_paths(self):
        payload = {
            "directory": {
                "item": [
                    {"name": "index.json", "size": "", "type": "text.gif"},
                    {"name": "index.html", "size": "", "type": "text.gif"},
                    {"name": "annual.htm", "size": "120", "type": "text.gif"},
                    {"name": "nested/extension.xsd", "size": "42"},
                    {"name": "../escape.txt", "size": "1"},
                    {"name": "nested/../../escape.txt", "size": "1"},
                    {"name": "/absolute.txt", "size": "1"},
                    {"name": "bad\\path.txt", "size": "1"},
                    {"name": "annual.htm", "size": "120"},
                ]
            }
        }
        entries, warnings = parse_filing_archive_index(json.dumps(payload))
        self.assertEqual(
            [entry.name for entry in entries],
            ["annual.htm", "nested/extension.xsd"],
        )
        self.assertEqual(entries[0].size, 120)
        self.assertEqual(entries[1].size, 42)
        self.assertEqual(len(warnings), 5)
        self.assertTrue(any("../escape.txt" in item for item in warnings))
        self.assertTrue(
            any("nested/../../escape.txt" in item for item in warnings)
        )
        self.assertTrue(
            any("duplicate SEC archive entry" in item for item in warnings)
        )

    def test_caps_manifest_entries_and_reports_truncation(self):
        payload = {
            "directory": {
                "item": [
                    {"name": "one.txt", "size": "1"},
                    {"name": "two.txt", "size": "2"},
                ]
            }
        }
        entries, warnings = parse_filing_archive_index(
            json.dumps(payload), max_entries=1
        )
        self.assertEqual([entry.name for entry in entries], ["one.txt"])
        self.assertTrue(any("limit reached" in item for item in warnings))

    def test_rejects_invalid_manifest_shapes(self):
        with self.assertRaisesRegex(ValueError, "directory.item"):
            parse_filing_archive_index('{"files": []}')


class SecFilingArtifactExtractionTests(unittest.IsolatedAsyncioTestCase):
    async def test_extracts_html_text_and_xlsx_cells(self):
        html, html_status = await extract_filing_artifact(
            "exhibit.html",
            b"<html><body><h1>Exhibit</h1><p>Material agreement.</p></body></html>",
            content_type="text/html",
        )
        self.assertEqual(html_status, "html_extracted")
        self.assertIn("Material agreement", html)

        spreadsheet, spreadsheet_status = await extract_filing_artifact(
            "Financial_Report.xlsx",
            _xlsx_fixture(),
            content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        )
        self.assertEqual(spreadsheet_status, "spreadsheet_extracted")
        self.assertIn("Sheet: Financials", spreadsheet)
        self.assertIn("A1=Revenue", spreadsheet)
        self.assertIn("B1=123.45", spreadsheet)
        self.assertIn("C1=246.9 [formula: B1*2]", spreadsheet)

    async def test_extracts_docx_paragraphs_and_pptx_slides(self):
        docx = io.BytesIO()
        with zipfile.ZipFile(docx, "w", zipfile.ZIP_DEFLATED) as archive:
            archive.writestr(
                "word/document.xml",
                """<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">
                  <w:body><w:p><w:r><w:t>Material agreement</w:t></w:r></w:p></w:body>
                </w:document>""",
            )
            archive.writestr(
                "word/header1.xml",
                """<w:hdr xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">
                  <w:p><w:r><w:t>Confidential</w:t></w:r></w:p>
                </w:hdr>""",
            )
        word, word_status = await extract_filing_artifact(
            "exhibit.docx", docx.getvalue()
        )
        self.assertEqual(word_status, "office_document_extracted")
        self.assertIn("Material agreement", word)
        self.assertIn("Confidential", word)

        pptx = io.BytesIO()
        with zipfile.ZipFile(pptx, "w", zipfile.ZIP_DEFLATED) as archive:
            archive.writestr(
                "ppt/slides/slide1.xml",
                """<p:sld xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main"
                     xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main">
                  <p:sp><p:txBody><a:p><a:r><a:t>Quarterly results</a:t></a:r></a:p></p:txBody></p:sp>
                </p:sld>""",
            )
        slides, slides_status = await extract_filing_artifact(
            "investor-presentation.pptx", pptx.getvalue()
        )
        self.assertEqual(slides_status, "office_document_extracted")
        self.assertIn("Quarterly results", slides)

    async def test_extracts_text_members_from_xbrl_zip_and_ignores_traversal(
        self,
    ):
        content, status = await extract_filing_artifact(
            "issuer-xbrl.zip",
            _zip_fixture(),
            content_type="application/zip",
        )
        self.assertEqual(status, "archive_text_extracted")
        self.assertIn("custom concepts", content)
        self.assertIn("presentation arcs", content)
        self.assertNotIn("must never be extracted", content)

    async def test_nested_archive_expansion_is_bounded(self):
        content, status = await extract_filing_artifact(
            "issuer-xbrl.zip",
            _zip_fixture(),
            content_type="application/zip",
            max_archive_entries=1,
        )
        self.assertEqual(status, "extraction_failed")
        self.assertIn("entry-count limit", content)

    async def test_rejects_xml_with_entity_declarations_in_spreadsheet(self):
        output = io.BytesIO()
        with zipfile.ZipFile(output, "w") as archive:
            archive.writestr(
                "xl/workbook.xml",
                '<!DOCTYPE workbook [<!ENTITY x "boom">]><workbook/>',
            )
            archive.writestr(
                "xl/_rels/workbook.xml.rels",
                '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"/>',
            )
        _, status = await extract_filing_artifact(
            "data.xlsx", output.getvalue()
        )
        self.assertEqual(status, "extraction_failed")

    async def test_keeps_unknown_binary_as_metadata_only(self):
        content, status = await extract_filing_artifact(
            "image.png", b"\\x89PNG", content_type="image/png"
        )
        self.assertEqual(content, "")
        self.assertEqual(status, "metadata_only_binary")


class SecFilingArchiveClientTests(unittest.IsolatedAsyncioTestCase):
    @respx.mock
    async def test_inventories_downloads_extracts_and_hashes_filing_artifacts(
        self,
    ):
        filing = SecFiling(
            cik="0000320193",
            accession_number=ACCESSION,
            form="10-K",
            filing_date=date(2024, 2, 1),
            report_date=date(2023, 12, 30),
            primary_document="annual.htm",
        )
        manifest = {
            "directory": {
                "item": [
                    {"name": "index.json", "size": ""},
                    {"name": "annual.htm", "size": "65"},
                    {"name": ACCESSION_FILENAME, "size": "40"},
                    {"name": "exhibit-31.txt", "size": "25"},
                    {"name": "chart.png", "size": "4"},
                ]
            }
        }
        routes = [
            respx.get(BASE + "index.json").mock(
                return_value=httpx.Response(200, json=manifest)
            ),
            respx.get(BASE + "annual.htm").mock(
                return_value=httpx.Response(
                    200,
                    text="<html><body><h1>Annual filing</h1><p>Revenue 123.</p></body></html>",
                    headers={"content-type": "text/html; charset=utf-8"},
                )
            ),
            respx.get(BASE + ACCESSION_FILENAME).mock(
                return_value=httpx.Response(
                    200,
                    text="SEC complete submission text",
                    headers={"content-type": "text/plain; charset=utf-8"},
                )
            ),
            respx.get(BASE + "exhibit-31.txt").mock(
                return_value=httpx.Response(
                    200,
                    text="Certification by chief executive officer",
                    headers={"content-type": "text/plain; charset=utf-8"},
                )
            ),
            respx.get(BASE + "chart.png").mock(
                return_value=httpx.Response(
                    200,
                    content=b"\\x89PNG",
                    headers={"content-type": "image/png"},
                )
            ),
        ]
        async with SecEdgarClient(user_agent=USER_AGENT) as client:
            result = await client.get_filing_archive(
                filing,
                max_artifacts=10,
                max_manifest_entries=100,
                max_artifact_bytes=1_000_000,
                max_total_artifact_bytes=2_000_000,
                max_archive_entries=100,
                max_archive_uncompressed_bytes=1_000_000,
            )

        self.assertEqual(result.listed_file_count, 4)
        self.assertEqual(
            [item.filename for item in result.artifacts],
            [
                "annual.htm",
                ACCESSION_FILENAME,
                "chart.png",
                "exhibit-31.txt",
            ],
        )
        primary = result.artifacts[0]
        self.assertTrue(primary.is_primary)
        self.assertEqual(primary.extraction_status, "html_extracted")
        self.assertIn("Revenue 123", primary.content)
        self.assertTrue(primary.source.sha256)
        self.assertEqual(
            result.artifacts[1].extraction_status, "text_extracted"
        )
        self.assertEqual(
            result.artifacts[2].extraction_status, "metadata_only_binary"
        )
        self.assertEqual(result.artifacts[2].raw_content, b"\\x89PNG")
        self.assertEqual(
            result.artifacts[3].content,
            "Certification by chief executive officer",
        )
        self.assertEqual(len(routes), 5)
        self.assertTrue(
            all(
                call.request.headers["User-Agent"] == USER_AGENT
                for call in respx.calls
            )
        )

    @respx.mock
    async def test_rejects_redirect_outside_accession_folder(self):
        filing = SecFiling(
            cik="0000320193",
            accession_number=ACCESSION,
            form="10-K",
            filing_date=date(2024, 2, 1),
            report_date=None,
            primary_document="annual.htm",
        )
        manifest = {
            "directory": {"item": [{"name": "annual.htm", "size": "10"}]}
        }
        respx.get(BASE + "index.json").mock(
            return_value=httpx.Response(200, json=manifest)
        )
        artifact_route = respx.get(BASE + "annual.htm").mock(
            return_value=httpx.Response(
                302, headers={"location": "https://evil.example/steal"}
            )
        )
        async with SecEdgarClient(user_agent=USER_AGENT) as client:
            result = await client.get_filing_archive(
                filing,
                max_artifacts=5,
                max_manifest_entries=10,
                max_artifact_bytes=1000,
                max_total_artifact_bytes=1000,
                max_archive_entries=10,
                max_archive_uncompressed_bytes=1000,
            )
        self.assertTrue(artifact_route.called)
        self.assertEqual(
            result.artifacts[0].extraction_status, "download_failed"
        )
        self.assertIn("accession directory", result.artifacts[0].error)
        self.assertFalse(
            any("evil.example" in str(call.request.url) for call in respx.calls)
        )

    @respx.mock
    async def test_per_file_size_limit_is_recorded_without_downloading(self):
        filing = SecFiling(
            cik="0000320193",
            accession_number=ACCESSION,
            form="10-K",
            filing_date=date(2024, 2, 1),
            report_date=None,
            primary_document="large.txt",
        )
        manifest = {
            "directory": {"item": [{"name": "large.txt", "size": "5000"}]}
        }
        respx.get(BASE + "index.json").mock(
            return_value=httpx.Response(200, json=manifest)
        )
        async with SecEdgarClient(user_agent=USER_AGENT) as client:
            result = await client.get_filing_archive(
                filing,
                max_artifacts=5,
                max_manifest_entries=10,
                max_artifact_bytes=100,
                max_total_artifact_bytes=100,
                max_archive_entries=10,
                max_archive_uncompressed_bytes=100,
            )
        self.assertEqual(
            result.artifacts[0].extraction_status,
            "skipped_per_file_limit",
        )
        self.assertEqual(len(respx.calls), 1)


if __name__ == "__main__":
    unittest.main()
