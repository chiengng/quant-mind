"""Mocked end-to-end SEC collection flow tests."""

import unittest
from datetime import date
from decimal import Decimal

import httpx
import respx

from quantmind.configs.sec_edgar import (
    SecFilingDocumentsCfg,
    SecFinancialsCfg,
    SecInlineXbrlCfg,
)
from quantmind.flows.sec_edgar import (
    collect_sec_filing_documents,
    collect_sec_financials,
    collect_sec_inline_xbrl,
)
from quantmind.preprocess.sec_edgar import (
    SEC_ARCHIVES_URL,
    SEC_FACTS_URL,
    SEC_SUBMISSIONS_FILE_URL,
    SEC_SUBMISSIONS_URL,
    SEC_TICKERS_URL,
)


class SecCollectionFlowTests(unittest.IsolatedAsyncioTestCase):
    @respx.mock
    async def test_collects_ticker_filings_and_company_facts(self):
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
                    "accessionNumber": ["0001"],
                    "filingDate": ["2024-02-01"],
                    "reportDate": ["2023-12-30"],
                    "form": ["10-K"],
                    "primaryDocument": ["aapl.htm"],
                    "primaryDocDescription": ["Annual report"],
                    "acceptanceDateTime": ["20240201120000"],
                }
            }
        }
        facts = {
            "facts": {
                "us-gaap": {
                    "Revenues": {
                        "label": "Revenue",
                        "units": {
                            "USD": [
                                {
                                    "val": 100,
                                    "start": "2023-01-01",
                                    "end": "2023-12-30",
                                    "accn": "0001",
                                    "form": "10-K",
                                    "filed": "2024-02-01",
                                }
                            ]
                        },
                    }
                }
            }
        }
        headers = {"User-Agent": "QuantMind test test@example.org"}
        respx.get(SEC_TICKERS_URL).mock(
            return_value=httpx.Response(200, json=ticker_payload)
        )
        respx.get(SEC_SUBMISSIONS_URL.format(cik="0000320193")).mock(
            return_value=httpx.Response(200, json=submissions)
        )
        respx.get(SEC_FACTS_URL.format(cik="0000320193")).mock(
            return_value=httpx.Response(200, json=facts)
        )
        cfg = SecFinancialsCfg(
            user_agent=headers["User-Agent"], start_date=date(2024, 1, 1)
        )
        result = await collect_sec_financials("AAPL", cfg=cfg)
        self.assertEqual(result.issuer.cik, "0000320193")
        self.assertEqual(len(result.filings), 1)
        self.assertEqual(result.normalized[0][0], "revenue")
        self.assertEqual(result.normalized[0][1].value, 100)
        self.assertEqual(len(result.sources), 2)
        self.assertEqual(len(respx.calls), 3)
        self.assertEqual(
            respx.calls[0].request.headers["User-Agent"], headers["User-Agent"]
        )

    @respx.mock
    async def test_historical_shard_with_end_date_only_is_loaded_and_filtered(
        self,
    ):
        ticker_payload = {
            "0": {"cik_str": 320193, "ticker": "AAPL", "title": "Apple Inc."}
        }
        submissions = {
            "filings": {
                "recent": {
                    "accessionNumber": ["recent"],
                    "filingDate": ["2024-02-01"],
                    "reportDate": ["2023-12-31"],
                    "form": ["10-K"],
                    "primaryDocument": ["recent.htm"],
                },
                "files": [
                    {
                        "name": "CIK0000320193-submissions-001.json",
                        "filingFrom": "2020-01-01",
                        "filingTo": "2020-12-31",
                    }
                ],
            }
        }
        historical_shard = {
            "accessionNumber": ["historical"],
            "filingDate": ["2020-02-01"],
            "reportDate": ["2019-12-31"],
            "form": ["10-K"],
            "primaryDocument": ["historical.htm"],
        }
        facts = {
            "facts": {
                "us-gaap": {
                    "Revenues": {
                        "label": "Revenue",
                        "units": {
                            "USD": [
                                {
                                    "val": 90,
                                    "start": "2019-01-01",
                                    "end": "2019-12-31",
                                    "accn": "historical",
                                    "form": "10-K",
                                    "filed": "2020-02-01",
                                },
                                {
                                    "val": 100,
                                    "start": "2023-01-01",
                                    "end": "2023-12-31",
                                    "accn": "recent",
                                    "form": "10-K",
                                    "filed": "2024-02-01",
                                },
                            ]
                        },
                    }
                }
            }
        }
        respx.get(SEC_TICKERS_URL).mock(
            return_value=httpx.Response(200, json=ticker_payload)
        )
        respx.get(SEC_SUBMISSIONS_URL.format(cik="0000320193")).mock(
            return_value=httpx.Response(200, json=submissions)
        )
        shard_url = SEC_SUBMISSIONS_FILE_URL.format(
            name="CIK0000320193-submissions-001.json"
        )
        respx.get(shard_url).mock(
            return_value=httpx.Response(200, json=historical_shard)
        )
        respx.get(SEC_FACTS_URL.format(cik="0000320193")).mock(
            return_value=httpx.Response(200, json=facts)
        )
        cfg = SecFinancialsCfg(
            user_agent="QuantMind test test@example.org",
            end_date=date(2021, 1, 1),
        )

        result = await collect_sec_financials("AAPL", cfg=cfg)

        self.assertEqual(
            [filing.accession_number for filing in result.filings],
            ["historical"],
        )
        self.assertEqual(
            [fact.accession_number for fact in result.facts], ["historical"]
        )
        self.assertEqual(len(result.sources), 3)
        self.assertTrue(respx.get(shard_url).called)

    @respx.mock
    async def test_collects_bounded_primary_filing_document_without_facts(self):
        ticker_payload = {
            "0": {"cik_str": 320193, "ticker": "AAPL", "title": "Apple Inc."}
        }
        submissions = {
            "filings": {
                "recent": {
                    "accessionNumber": [
                        "000032019324000001",
                        "000032019324000002",
                    ],
                    "filingDate": ["2024-02-01", "2024-03-01"],
                    "reportDate": ["2023-12-30", "2024-01-31"],
                    "form": ["10-K", "10-Q"],
                    "primaryDocument": ["annual.htm", "quarter.htm"],
                }
            }
        }
        html = (
            "<html><body><h1>Business</h1><p>Long description.</p>"
            "<table><tr><th>Revenue</th><th>Value</th></tr>"
            "<tr><td>Products</td><td>125</td></tr></table></body></html>"
        )
        respx.get(SEC_TICKERS_URL).mock(
            return_value=httpx.Response(200, json=ticker_payload)
        )
        respx.get(SEC_SUBMISSIONS_URL.format(cik="0000320193")).mock(
            return_value=httpx.Response(200, json=submissions)
        )
        document_url = SEC_ARCHIVES_URL.format(
            cik=320193, accession="000032019324000001", document="annual.htm"
        )
        document_route = respx.get(document_url).mock(
            return_value=httpx.Response(
                200,
                text=html,
                headers={"content-type": "text/html; charset=utf-8"},
            )
        )
        cfg = SecFilingDocumentsCfg(
            user_agent="QuantMind test test@example.org",
            start_date=date(2024, 1, 1),
            max_documents=1,
        )
        result = await collect_sec_filing_documents("AAPL", cfg=cfg)
        self.assertEqual(result.issuer.name, "Apple Inc.")
        self.assertEqual(len(result.documents), 1)
        self.assertTrue(document_route.called)
        self.assertIn("125", result.documents[0].content)
        self.assertEqual(len(result.sources), 1)
        self.assertEqual(len(respx.calls), 3)
        self.assertNotIn(
            SEC_FACTS_URL.format(cik="0000320193"),
            [str(call.request.url) for call in respx.calls],
        )
        self.assertTrue(result.documents[0].source.sha256)


    @respx.mock
    async def test_collects_inline_xbrl_resources_without_company_facts(self):
        ticker_payload = {
            "0": {"cik_str": 320193, "ticker": "AAPL", "title": "Apple Inc."}
        }
        submissions = {
            "filings": {
                "recent": {
                    "accessionNumber": ["000032019324000001"],
                    "filingDate": ["2024-02-01"],
                    "reportDate": ["2023-12-30"],
                    "form": ["10-K"],
                    "primaryDocument": ["annual.htm"],
                }
            }
        }
        html = (
            '<html xmlns:ix="http://www.xbrl.org/2013/inlineXBRL" '
            'xmlns:xbrli="http://www.xbrl.org/2003/instance">'
            "<ix:header><ix:resources>"
            '<xbrli:context id="C1"><xbrli:entity>'
            '<xbrli:identifier scheme="https://www.sec.gov/CIK">320193</xbrli:identifier>'
            "</xbrli:entity><xbrli:period>"
            "<xbrli:instant>2023-12-30</xbrli:instant>"
            "</xbrli:period></xbrli:context>"
            '<xbrli:unit id="USD"><xbrli:measure>iso4217:USD</xbrli:measure></xbrli:unit>'
            "</ix:resources></ix:header><body>"
            '<ix:nonFraction name="us-gaap:Assets" contextRef="C1" '
            'unitRef="USD" format="ixt:numdotdecimal">123.45</ix:nonFraction>'
            "</body></html>"
        )
        respx.get(SEC_TICKERS_URL).mock(
            return_value=httpx.Response(200, json=ticker_payload)
        )
        respx.get(SEC_SUBMISSIONS_URL.format(cik="0000320193")).mock(
            return_value=httpx.Response(200, json=submissions)
        )
        document_url = SEC_ARCHIVES_URL.format(
            cik=320193,
            accession="000032019324000001",
            document="annual.htm",
        )
        document_route = respx.get(document_url).mock(
            return_value=httpx.Response(
                200,
                text=html,
                headers={"content-type": "text/html; charset=utf-8"},
            )
        )
        cfg = SecInlineXbrlCfg(
            user_agent="QuantMind test test@example.org",
            start_date=date(2024, 1, 1),
            max_documents=1,
        )
        result = await collect_sec_inline_xbrl("AAPL", cfg=cfg)

        self.assertEqual(result.issuer.name, "Apple Inc.")
        self.assertEqual(len(result.documents), 1)
        self.assertTrue(document_route.called)
        self.assertEqual(len(result.documents[0].data.facts), 1)
        self.assertEqual(
            result.documents[0].data.facts[0].decimal_value, Decimal("123.45")
        )
        self.assertEqual(result.documents[0].data.contexts[0].id, "C1")
        self.assertEqual(result.documents[0].data.units[0].id, "USD")
        self.assertEqual(len(result.sources), 2)
        self.assertNotIn(
            SEC_FACTS_URL.format(cik="0000320193"),
            [str(call.request.url) for call in respx.calls],
        )
        self.assertTrue(result.documents[0].source.sha256)


if __name__ == "__main__":
    unittest.main()
