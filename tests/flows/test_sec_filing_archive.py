"""Flow-level tests for full SEC filing archive extraction."""

import unittest
from datetime import date

import httpx
import respx

from quantmind.configs.sec_edgar import SecFilingArchiveCfg
from quantmind.flows.sec_edgar import collect_sec_filing_archive
from quantmind.preprocess.sec_edgar import (
    SEC_ARCHIVES_URL,
    SEC_SUBMISSIONS_URL,
    SEC_TICKERS_URL,
)

CIK = "0000320193"
ACCESSION = "000032019324000001"
BASE = (
    "https://www.sec.gov/Archives/edgar/data/320193/"
    "000032019324000001/"
)


class SecFilingArchiveFlowTests(unittest.IsolatedAsyncioTestCase):
    @respx.mock
    async def test_collects_primary_document_and_exhibits_from_accession_manifest(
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
                    {"name": "annual.htm", "size": "80"},
                    {"name": "exhibit-31.txt", "size": "33"},
                ]
            }
        }
        headers = {"User-Agent": "QuantMind archive flow test@example.org"}
        respx.get(SEC_TICKERS_URL).mock(
            return_value=httpx.Response(200, json=ticker_payload)
        )
        respx.get(SEC_SUBMISSIONS_URL.format(cik=CIK)).mock(
            return_value=httpx.Response(200, json=submissions)
        )
        respx.get(BASE + "index.json").mock(
            return_value=httpx.Response(200, json=manifest)
        )
        primary_route = respx.get(BASE + "annual.htm").mock(
            return_value=httpx.Response(
                200,
                text="<html><body><h1>Annual Report</h1><p>Revenue was 123.</p></body></html>",
                headers={"content-type": "text/html; charset=utf-8"},
            )
        )
        exhibit_route = respx.get(BASE + "exhibit-31.txt").mock(
            return_value=httpx.Response(
                200,
                text="Chief executive officer certification",
                headers={"content-type": "text/plain; charset=utf-8"},
            )
        )
        cfg = SecFilingArchiveCfg(
            user_agent=headers["User-Agent"],
            start_date=date(2024, 1, 1),
            max_documents=1,
            max_artifacts=10,
            max_manifest_entries=100,
            max_artifact_bytes=1_000_000,
            max_total_artifact_bytes=2_000_000,
        )
        result = await collect_sec_filing_archive("AAPL", cfg=cfg)

        self.assertEqual(result.issuer.name, "Apple Inc.")
        self.assertEqual(len(result.documents), 1)
        archive = result.documents[0]
        self.assertEqual(archive.listed_file_count, 2)
        self.assertEqual(
            [artifact.filename for artifact in archive.artifacts],
            ["annual.htm", "exhibit-31.txt"],
        )
        self.assertTrue(primary_route.called)
        self.assertTrue(exhibit_route.called)
        self.assertIn("Revenue was 123", archive.artifacts[0].content)
        self.assertIn(
            "Chief executive officer certification",
            archive.artifacts[1].content,
        )
        self.assertEqual(len(result.sources), 4)
        self.assertFalse(result.warnings)

    def test_archive_cfg_exposes_separate_transfer_and_expansion_budgets(self):
        cfg = SecFilingArchiveCfg(
            user_agent="QuantMind config test@example.org"
        )
        self.assertEqual(cfg.max_documents, 1)
        self.assertEqual(cfg.max_artifacts, 250)
        self.assertGreater(
            cfg.max_total_artifact_bytes, cfg.max_artifact_bytes
        )
        self.assertGreater(
            cfg.max_archive_uncompressed_bytes, cfg.max_artifact_bytes
        )


if __name__ == "__main__":
    unittest.main()
