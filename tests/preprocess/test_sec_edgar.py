"""Offline tests for SEC EDGAR parsing and normalization."""
import unittest
from datetime import date
from decimal import Decimal

from quantmind.preprocess.sec_edgar import (
    filter_sec_filings, normalize_sec_facts, parse_company_facts,
    parse_submissions, parse_ticker_mapping,
)


class SecEdgarParsingTests(unittest.TestCase):
    def test_ticker_mapping_zero_pads_cik(self):
        result = parse_ticker_mapping(
            {"0": {"cik_str": 320193, "ticker": "AAPL", "title": "Apple Inc."}}
        )
        self.assertEqual(result["AAPL"].cik, "0000320193")

    def test_submissions_recent_and_amendment_preserved(self):
        payload = {"filings": {"recent": {
            "accessionNumber": ["0001", "0002"],
            "filingDate": ["2024-02-01", "2024-02-02"],
            "reportDate": ["2023-12-31", "2023-12-31"],
            "form": ["10-K", "10-K/A"],
            "primaryDocument": ["a.htm", "b.htm"],
            "primaryDocDescription": ["Annual", "Amended"],
            "acceptanceDateTime": ["", ""],
        }}}
        filings = parse_submissions("320193", payload)
        self.assertEqual(len(filings), 2)
        self.assertEqual(filings[1].form, "10-K/A")
        self.assertEqual(
            filings[0].document_url,
            "https://www.sec.gov/Archives/edgar/data/320193/0001/a.htm",
        )
        self.assertEqual(
            len(filter_sec_filings(filings, forms=("10-K", "10-K/A"))),
            2,
        )

    def test_historical_shard_top_level_arrays(self):
        payload = {"accessionNumber": ["a"], "filingDate": ["2020-01-01"],
                   "reportDate": ["2019-09-30"], "form": ["10-Q"],
                   "primaryDocument": ["q.htm"], "primaryDocDescription": [""],
                   "acceptanceDateTime": [""]}
        self.assertEqual(
            parse_submissions("1", payload)[0].report_date,
            date(2019, 9, 30),
        )

    def test_company_facts_decimal_and_context(self):
        payload = {
            "facts": {
                "us-gaap": {
                    "Revenues": {"label": "Revenue", "units": {
            "USD": [{"val": 123.45, "end": "2023-12-31", "start": "2023-01-01",
                     "accn": "abc", "form": "10-K", "filed": "2024-02-01",
                     "fy": 2023, "fp": "FY", "frame": "CY2023"}]}}}}}
        fact = parse_company_facts("1", payload)[0]
        self.assertEqual(fact.value, Decimal("123.45"))
        self.assertEqual(fact.accession_number, "abc")
        self.assertEqual(normalize_sec_facts((fact,))[0][0], "revenue")

    def test_invalid_nonfinite_values_are_ignored(self):
        payload = {"facts": {"us-gaap": {"Assets": {"units": {
            "USD": [{"val": "NaN", "end": "2023-12-31"}]}}}}}
        self.assertEqual(parse_company_facts("1", payload), ())


if __name__ == "__main__":
    unittest.main()
