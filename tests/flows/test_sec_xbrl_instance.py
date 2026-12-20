"""Flow-level tests for native XBRL instance extraction from filing archives."""

import io
import unittest
import zipfile
from datetime import date

import httpx
import respx

from quantmind.configs.sec_edgar import SecXbrlInstanceCfg
from quantmind.flows.sec_edgar import collect_sec_xbrl_instances
from quantmind.preprocess.sec_edgar import (
    SEC_SUBMISSIONS_URL,
    SEC_TICKERS_URL,
)

CIK = "0000320193"
ACCESSION = "0000320193-24-000001"
BASE = (
    "https://www.sec.gov/Archives/edgar/data/320193/"
    "000032019324000001/"
)
INSTANCE = """\
<xbrli:xbrl xmlns:xbrli="http://www.xbrl.org/2003/instance"
 xmlns:link="http://www.xbrl.org/2003/linkbase"
 xmlns:xlink="http://www.w3.org/1999/xlink"
 xmlns:ex="urn:example">
 <link:schemaRef xlink:type="simple" xlink:href="issuer.xsd"/>
 <xbrli:context id="FY">
  <xbrli:entity><xbrli:identifier scheme="https://www.sec.gov/CIK">320193</xbrli:identifier></xbrli:entity>
  <xbrli:period><xbrli:startDate>2024-01-01</xbrli:startDate><xbrli:endDate>2024-12-31</xbrli:endDate></xbrli:period>
 </xbrli:context>
 <xbrli:unit id="USD"><xbrli:measure>iso4217:USD</xbrli:measure></xbrli:unit>
 <ex:Revenue id="revenue" contextRef="FY" unitRef="USD" decimals="0">100</ex:Revenue>
</xbrli:xbrl>
"""


def _xbrl_zip() -> bytes:
    output = io.BytesIO()
    with zipfile.ZipFile(output, "w", zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("reports/issuer-instance.xml", INSTANCE)
        archive.writestr("taxonomy/issuer.xsd", "<xs:schema/>")
        archive.writestr("../escape.xml", "<xbrli:xbrl/>")
        archive.writestr("images/chart.png", b"\x89PNG")
    return output.getvalue()


class SecXbrlInstanceFlowTests(unittest.IsolatedAsyncioTestCase):
    @respx.mock
    async def test_collects_native_instance_from_xbrl_zip_and_preserves_provenance(
        self,
    ):
        ticker_payload = {
            "0": {
                "cik_str": 320193,
                "ticker": "AAPL",
                "title": "Apple Inc.",
            }
        }
        submissions = {
            "filings": {
                "recent": {
                    "accessionNumber": [ACCESSION],
                    "filingDate": ["2024-02-01"],
                    "reportDate": ["2023-12-30"],
                    "form": ["10-K"],
                    "primaryDocument": ["annual.htm"],
                    "primaryDocDescription": ["Annual report"],
                }
            }
        }
        manifest = {
            "directory": {
                "item": [
                    {"name": "annual.htm", "size": "20"},
                    {"name": "issuer-xbrl.zip", "size": str(len(_xbrl_zip()))},
                    {"name": "native-instance.xml", "size": str(len(INSTANCE))},
                ]
            }
        }
        headers = {"User-Agent": "QuantMind instance test@example.org"}
        respx.get(SEC_TICKERS_URL).mock(
            return_value=httpx.Response(200, json=ticker_payload)
        )
        respx.get(SEC_SUBMISSIONS_URL.format(cik=CIK)).mock(
            return_value=httpx.Response(200, json=submissions)
        )
        respx.get(BASE + "index.json").mock(
            return_value=httpx.Response(200, json=manifest)
        )
        respx.get(BASE + "annual.htm").mock(
            return_value=httpx.Response(
                200,
                text="<html><body>Annual report</body></html>",
                headers={"content-type": "text/html; charset=utf-8"},
            )
        )
        xbrl_route = respx.get(BASE + "issuer-xbrl.zip").mock(
            return_value=httpx.Response(
                200,
                content=_xbrl_zip(),
                headers={"content-type": "application/zip"},
            )
        )
        instance_route = respx.get(BASE + "native-instance.xml").mock(
            return_value=httpx.Response(
                200,
                text=INSTANCE,
                headers={"content-type": "application/xml; charset=utf-8"},
            )
        )
        cfg = SecXbrlInstanceCfg(
            user_agent=headers["User-Agent"],
            start_date=date(2024, 1, 1),
            max_documents=1,
            max_artifacts=10,
            max_manifest_entries=100,
            max_artifact_bytes=1_000_000,
            max_total_artifact_bytes=2_000_000,
            max_archive_entries=100,
            max_archive_uncompressed_bytes=1_000_000,
            max_instance_documents=5,
        )
        result = await collect_sec_xbrl_instances("AAPL", cfg=cfg)

        self.assertEqual(result.issuer.name, "Apple Inc.")
        self.assertEqual(len(result.documents), 2)
        zip_document = next(
            item
            for item in result.documents
            if item.filename.endswith("reports/issuer-instance.xml")
        )
        direct_document = next(
            item
            for item in result.documents
            if item.filename == "native-instance.xml"
        )
        self.assertEqual(len(zip_document.data.contexts), 1)
        self.assertEqual(len(zip_document.data.units), 1)
        self.assertEqual(len(zip_document.data.facts), 1)
        self.assertEqual(zip_document.data.facts[0].raw_value, "100")
        self.assertEqual(
            zip_document.data.facts[0].concept_qname,
            "{urn:example}Revenue",
        )
        self.assertIsNotNone(zip_document.container_source)
        self.assertIn("issuer-xbrl.zip!/", zip_document.source.url)
        self.assertEqual(len(zip_document.source.sha256), 64)
        self.assertIsNone(direct_document.container_source)
        self.assertEqual(direct_document.data.facts[0].raw_value, "100")
        self.assertIn(zip_document.source, result.sources)
        self.assertTrue(xbrl_route.called)
        self.assertTrue(instance_route.called)
        self.assertTrue(
            any("unsafe XBRL ZIP member" in item for item in result.warnings)
        )

    def test_instance_cfg_exposes_a_separate_instance_count_limit(self):
        cfg = SecXbrlInstanceCfg(
            user_agent="QuantMind config test@example.org"
        )
        self.assertEqual(cfg.max_documents, 1)
        self.assertEqual(cfg.max_instance_documents, 100)
        self.assertGreater(cfg.max_instance_documents, cfg.max_documents)


if __name__ == "__main__":
    unittest.main()
