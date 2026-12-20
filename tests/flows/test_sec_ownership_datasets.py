"""Mocked flow tests for SEC insider and Form 13F dataset downloads."""

import hashlib
import io
import unittest
import zipfile

import httpx
import respx

from quantmind.configs.sec_edgar import (
    SecForm13FCfg,
    SecInsiderTransactionsCfg,
)
from quantmind.flows.sec_edgar import (
    collect_sec_form13f_holdings,
    collect_sec_insider_transactions,
)
from quantmind.preprocess.sec_edgar import SEC_TICKERS_URL

INSIDER_URL = (
    "https://www.sec.gov/files/datastandardsinnovation/data/"
    "insider-transactions-data-sets/2026q3_form345.zip"
)
FORM13F_URL = (
    "https://www.sec.gov/files/datastandardsinnovation/data/"
    "form-13f-data-sets/01sep2026-30nov2026_form13f.zip"
)
USER_AGENT = "QuantMind ownership flow test@example.org"
TARGET_CUSIP = "037833100"
ACCESSION = "0000000123-24-000001"


def _zip_tables(tables: dict[str, str]) -> bytes:
    output = io.BytesIO()
    with zipfile.ZipFile(output, "w", zipfile.ZIP_DEFLATED) as archive:
        for name, value in tables.items():
            archive.writestr(name, value)
    return output.getvalue()


def _insider_archive() -> bytes:
    return _zip_tables(
        {
            "SUBMISSION.tsv": (
                "ACCESSION_NUMBER\tFILING_DATE\tDOCUMENT_TYPE\tISSUERCIK\n"
                f"{ACCESSION}\t15-FEB-2024\t4\t123\n"
            ),
            "REPORTINGOWNER.tsv": (
                "ACCESSION_NUMBER\tRPTOWNERCIK\tRPTOWNERNAME\n"
                f"{ACCESSION}\t9001\tJane Director\n"
            ),
            "NONDERIV_TRANS.tsv": (
                "ACCESSION_NUMBER\tNONDERIV_TRANS_SK\tTRANS_CODE\n"
                f"{ACCESSION}\t1\tP\n"
            ),
        }
    )


def _form13f_archive() -> bytes:
    return _zip_tables(
        {
            "SUBMISSION.tsv": (
                "ACCESSION_NUMBER\tFILING_DATE\tSUBMISSIONTYPE\tCIK\n"
                f"{ACCESSION}\t15-FEB-2024\t13F-HR\t9001\n"
            ),
            "COVERPAGE.tsv": (
                "ACCESSION_NUMBER\tFILINGMANAGER_NAME\n"
                f"{ACCESSION}\tExample Capital\n"
            ),
            "INFOTABLE.tsv": (
                "ACCESSION_NUMBER\tINFOTABLE_SK\tCUSIP\tVALUE\n"
                f"{ACCESSION}\t1\t{TARGET_CUSIP}\t10000\n"
            ),
        }
    )


class SecOwnershipDatasetFlowTests(unittest.IsolatedAsyncioTestCase):
    @respx.mock
    async def test_insider_flow_downloads_and_filters_by_issuer_cik(self):
        raw = _insider_archive()
        route = respx.get(INSIDER_URL).mock(
            return_value=httpx.Response(200, content=raw)
        )
        cfg = SecInsiderTransactionsCfg(
            user_agent=USER_AGENT,
            dataset_urls=(INSIDER_URL,),
        )

        result = await collect_sec_insider_transactions("123", cfg=cfg)

        self.assertTrue(route.called)
        self.assertEqual(result.issuer.cik, "0000000123")
        self.assertEqual(len(result.datasets), 1)
        dataset = result.datasets[0]
        self.assertEqual(dataset.source.url, INSIDER_URL)
        self.assertEqual(dataset.source.sha256, hashlib.sha256(raw).hexdigest())
        self.assertEqual(dataset.accession_count, 1)
        self.assertEqual(
            dataset.table("reportingowner").rows[0].get("rptownername"),
            "Jane Director",
        )
        self.assertEqual(result.sources, (dataset.source,))

    @respx.mock
    async def test_insider_flow_resolves_ticker(self):
        from quantmind.preprocess.sec_edgar import SEC_TICKERS_URL

        raw = _insider_archive()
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
        route = respx.get(INSIDER_URL).mock(
            return_value=httpx.Response(200, content=raw)
        )
        result = await collect_sec_insider_transactions(
            "EXM",
            cfg=SecInsiderTransactionsCfg(
                user_agent=USER_AGENT,
                dataset_urls=(INSIDER_URL,),
            ),
        )
        self.assertEqual(result.issuer.ticker, "EXM")
        self.assertTrue(route.called)

    @respx.mock
    async def test_13f_flow_filters_by_cusip_and_retains_source_hash(self):
        raw = _form13f_archive()
        route = respx.get(FORM13F_URL).mock(
            return_value=httpx.Response(200, content=raw)
        )
        cfg = SecForm13FCfg(
            user_agent=USER_AGENT,
            dataset_urls=(FORM13F_URL,),
        )

        result = await collect_sec_form13f_holdings(
            (TARGET_CUSIP.lower(), TARGET_CUSIP),
            cfg=cfg,
        )

        self.assertTrue(route.called)
        self.assertEqual(result.cusips, (TARGET_CUSIP,))
        self.assertEqual(len(result.datasets), 1)
        dataset = result.datasets[0]
        self.assertEqual(dataset.source.sha256, hashlib.sha256(raw).hexdigest())
        self.assertEqual(dataset.accession_count, 1)
        self.assertEqual(
            dataset.table("infotable").rows[0].get("cusip"), TARGET_CUSIP
        )
        self.assertEqual(
            dataset.table("coverpage").rows[0].get("filingmanager_name"),
            "Example Capital",
        )

    @respx.mock
    async def test_external_redirect_is_rejected_for_both_datasets(self):
        cfg = SecInsiderTransactionsCfg(
            user_agent=USER_AGENT,
            dataset_urls=(INSIDER_URL,),
        )
        respx.get(INSIDER_URL).mock(
            return_value=httpx.Response(
                302,
                headers={"location": "https://example.com/other.zip"},
            )
        )
        with self.assertRaisesRegex(ValueError, "official data-set path"):
            await collect_sec_insider_transactions("123", cfg=cfg)

        cfg13f = SecForm13FCfg(
            user_agent=USER_AGENT,
            dataset_urls=(FORM13F_URL,),
        )
        respx.get(FORM13F_URL).mock(
            return_value=httpx.Response(
                302,
                headers={"location": "https://www.sec.gov/Archives/edgar/file.zip"},
            )
        )
        with self.assertRaisesRegex(ValueError, "official data-set path"):
            await collect_sec_form13f_holdings((TARGET_CUSIP,), cfg=cfg13f)

    @respx.mock
    async def test_download_size_limit_is_enforced(self):
        raw = _insider_archive()
        respx.get(INSIDER_URL).mock(
            return_value=httpx.Response(200, content=raw)
        )
        cfg = SecInsiderTransactionsCfg(
            user_agent=USER_AGENT,
            dataset_urls=(INSIDER_URL,),
            max_dataset_bytes=10,
        )
        with self.assertRaisesRegex(ValueError, "declares|exceeds"):
            await collect_sec_insider_transactions("123", cfg=cfg)

    async def test_invalid_cusip_is_rejected_before_network(self):
        cfg = SecForm13FCfg(
            user_agent=USER_AGENT,
            dataset_urls=(FORM13F_URL,),
        )
        with self.assertRaisesRegex(ValueError, "nine letters or digits"):
            await collect_sec_form13f_holdings(("bad",), cfg=cfg)


if __name__ == "__main__":
    unittest.main()
