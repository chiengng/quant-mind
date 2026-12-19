"""Mocked end-to-end SEC collection flow tests."""

import unittest
from datetime import date

import httpx
import respx

from quantmind.configs.sec_edgar import SecFinancialsCfg
from quantmind.flows.sec_edgar import collect_sec_financials
from quantmind.preprocess.sec_edgar import (
    SEC_FACTS_URL,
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


if __name__ == "__main__":
    unittest.main()
