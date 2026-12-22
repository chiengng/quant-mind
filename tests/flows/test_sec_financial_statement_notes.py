"""Flow-level tests for issuer-filtered SEC Financial Statement and Notes data."""

import hashlib
import io
import unittest
import zipfile

import httpx
import respx

from quantmind.configs.sec_edgar import SecFinancialStatementNotesCfg
from quantmind.flows.sec_edgar import collect_sec_financial_statement_notes

URL = (
    "https://www.sec.gov/files/dera/data/"
    "financial-statement-notes-data-sets/2026_11_notes.zip"
)
USER_AGENT = "QuantMind notes flow test@example.org"


def _notes_archive() -> bytes:
    """Create a minimal SEC FSN-style archive for one issuer."""
    tables = {
        "sub": (
            "adsh\tcik\tname\tform\tfiled\tperiod\tfy\tfp\n"
            "0000000123-24-000001\t123\tExample Corp\t10-K\t20240215\t20231231\t2023\tFY\n"
        ),
        "num": (
            "adsh\ttag\tversion\tddate\tqtrs\tuom\tdimh\tiprx\tvalue\n"
            "0000000123-24-000001\tRevenue\t0000000123-24-000001\t20231231\t4\tUSD\t0\t1\t123456789\n"
        ),
    }
    output = io.BytesIO()
    with zipfile.ZipFile(output, "w", zipfile.ZIP_DEFLATED) as archive:
        for name, content in tables.items():
            archive.writestr(f"{name}.txt", content)
    return output.getvalue()


class SecFinancialStatementNotesFlowTests(unittest.IsolatedAsyncioTestCase):
    @respx.mock
    async def test_downloads_spooled_zip_and_returns_filtered_tables(self):
        raw = _notes_archive()
        route = respx.get(URL).mock(
            return_value=httpx.Response(
                200,
                content=raw,
                headers={"content-type": "application/zip"},
            )
        )
        cfg = SecFinancialStatementNotesCfg(
            user_agent=USER_AGENT,
            dataset_urls=(URL,),
            forms=("10-K",),
        )
        result = await collect_sec_financial_statement_notes("123", cfg=cfg)

        self.assertTrue(route.called)
        self.assertEqual(result.issuer.cik, "0000000123")
        self.assertEqual(result.issuer.name, "CIK 0000000123")
        self.assertEqual(len(result.datasets), 1)
        dataset = result.datasets[0]
        self.assertEqual(dataset.accession_count, 1)
        self.assertEqual(dataset.source.url, URL)
        self.assertEqual(dataset.source.sha256, hashlib.sha256(raw).hexdigest())
        self.assertEqual(dataset.table("num").rows[0].get("value"), "123456789")
        self.assertEqual(result.sources, (dataset.source,))
        self.assertTrue(
            any(
                "missing the optional TAG table" in item
                for item in result.warnings
            )
        )

    @respx.mock
    async def test_dataset_download_byte_limit_is_enforced(self):
        raw = _notes_archive()
        respx.get(URL).mock(return_value=httpx.Response(200, content=raw))
        cfg = SecFinancialStatementNotesCfg(
            user_agent=USER_AGENT,
            dataset_urls=(URL,),
            max_dataset_bytes=10,
        )
        with self.assertRaisesRegex(ValueError, "declares|exceeds"):
            await collect_sec_financial_statement_notes("123", cfg=cfg)

    @respx.mock
    async def test_external_redirect_is_rejected(self):
        respx.get(URL).mock(
            return_value=httpx.Response(
                302,
                headers={"location": "https://example.com/notes.zip"},
            )
        )
        cfg = SecFinancialStatementNotesCfg(
            user_agent=USER_AGENT,
            dataset_urls=(URL,),
        )
        with self.assertRaisesRegex(ValueError, "official data-set path"):
            await collect_sec_financial_statement_notes("123", cfg=cfg)

    @respx.mock
    async def test_ticker_lookup_is_used_when_input_is_not_cik(self):
        from quantmind.preprocess.sec_edgar import SEC_TICKERS_URL

        raw = _notes_archive()
        respx.get(SEC_TICKERS_URL).mock(
            return_value=httpx.Response(
                200,
                json={
                    "0": {
                        "cik_str": 123,
                        "ticker": "EXM",
                        "title": "Example Corp",
                    }
                },
            )
        )
        route = respx.get(URL).mock(
            return_value=httpx.Response(200, content=raw)
        )
        result = await collect_sec_financial_statement_notes(
            "EXM",
            cfg=SecFinancialStatementNotesCfg(
                user_agent=USER_AGENT, dataset_urls=(URL,)
            ),
        )
        self.assertEqual(result.issuer.ticker, "EXM")
        self.assertTrue(route.called)


if __name__ == "__main__":
    unittest.main()
