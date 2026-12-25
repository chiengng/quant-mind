"""Offline tests for SEC Financial Statement and Notes archive parsing."""

import io
import unittest
import zipfile
from datetime import date

from quantmind.preprocess.sec_edgar import SecIssuer
from quantmind.preprocess.sec_financial_statement_notes import (
    parse_sec_financial_statement_notes_archive,
)


def _dataset_zip(
    extension: str = ".txt", text_value: str = "Industrial components"
) -> bytes:
    """Build a compact representative eight-table SEC TSV archive."""
    tables = {
        "sub": (
            "adsh\tcik\tname\tform\tfiled\tperiod\tfy\tfp\n"
            "0000000123-24-000001\t123\tExample Corp\t10-K\t20240215\t20231231\t2023\tFY\n"
            "0000000456-24-000002\t456\tOther Corp\t10-K\t20240216\t20231231\t2023\tFY\n"
            "0000000123-24-000003\t123\tExample Corp\t8-K\t20240301\t20240301\t2024\tQ1\n"
        ),
        "num": (
            "adsh\ttag\tversion\tddate\tqtrs\tuom\tdimh\tiprx\tvalue\n"
            "0000000123-24-000001\tRevenue\t0000000123-24-000001\t20231231\t4\tUSD\t0\t1\t123456789\n"
            "0000000456-24-000002\tRevenue\t0000000456-24-000002\t20231231\t4\tUSD\t0\t1\t999\n"
            "0000000123-24-000001\tSegmentRevenue\t0000000123-24-000001\t20231231\t4\tUSD\t0123456789abcdef0123456789abcdef\t2\t456\n"
        ),
        "txt": (
            "adsh\ttag\tversion\tddate\tqtrs\tdimh\tiprx\tvalue\n"
            "0000000123-24-000001\tBusinessDescription\t0000000123-24-000001\t20231231\t0\t0\t1\t"
            + text_value
            + "\n"
        ),
        "tag": (
            "tag\tversion\tcustom\tabstract\tdatatype\tiord\tcrdr\ttlabel\tdoc\n"
            "Revenue\t0000000123-24-000001\t1\t0\tmonetaryItemType\tI\tcredit\tRevenue\tRevenue from product sales\n"
            "SegmentRevenue\t0000000123-24-000001\t1\t0\tmonetaryItemType\tI\tcredit\tSegment revenue\tRevenue by segment\n"
            "UnusedTag\t0000000123-24-000001\t1\t0\tstringItemType\tI\t\tUnused\tNot referenced\n"
            "BusinessDescription\t0000000123-24-000001\t1\t0\ttextBlockItemType\tI\t\tDescription\tBusiness description\n"
        ),
        "dim": (
            "dimh\tsegments\n"
            "0123456789abcdef0123456789abcdef\tProductOrService=Industrial;\n"
            "unused\t[us-gaap:GeographicalAxis=ex:EuropeMember]\n"
        ),
        "ren": (
            "adsh\treport\tline\ttext\n"
            "0000000123-24-000001\t1\t1\tIncome Statement\n"
            "0000000456-24-000002\t1\t1\tOther Statement\n"
        ),
        "pre": (
            "adsh\treport\tline\ttag\tversion\tplabel\n"
            "0000000123-24-000001\t1\t1\tRevenue\t0000000123-24-000001\tRevenue\n"
            "0000000456-24-000002\t1\t1\tOtherTag\t0000000456-24-000002\tOther tag\n"
        ),
        "cal": (
            "adsh\tgrp\tarc\tptag\tpversion\tctag\tcversion\tweight\n"
            "0000000123-24-000001\t1\t1\tRevenue\t0000000123-24-000001\tSegmentRevenue\t0000000123-24-000001\t1\n"
            "0000000456-24-000002\t1\t1\tOtherParent\t0000000456-24-000002\tOtherChild\t0000000456-24-000002\t1\n"
        ),
    }
    output = io.BytesIO()
    with zipfile.ZipFile(output, "w", zipfile.ZIP_DEFLATED) as archive:
        for name, content in tables.items():
            archive.writestr(f"{name}{extension}", content)
    return output.getvalue()


class SecFinancialStatementNotesParserTests(unittest.TestCase):
    def setUp(self):
        self.archive = _dataset_zip()
        self.issuer = SecIssuer(cik="0000000123", name="Example Corp")

    def parse(self, **kwargs):
        return parse_sec_financial_statement_notes_archive(
            io.BytesIO(self.archive), self.issuer, **kwargs
        )

    def test_accepts_long_text_block_fields_within_parser_limit(self):
        text_value = "x" * 150_000
        self.archive = _dataset_zip(text_value=text_value)
        tables, _, _ = self.parse()

        text_table = next(table for table in tables if table.name == "txt")
        self.assertEqual(
            len(text_table.rows[0].get("value") or ""), len(text_value)
        )

    def test_accepts_tsv_member_names(self):
        self.archive = _dataset_zip(".tsv")
        tables, accession_count, warnings = self.parse()

        self.assertEqual(accession_count, 1)
        self.assertEqual(warnings, ())
        self.assertIn("sub", {table.name for table in tables})

    def test_selects_issuer_accessions_and_joins_related_tables(self):
        tables, accession_count, warnings = self.parse()

        self.assertEqual(accession_count, 1)
        self.assertEqual(warnings, ())
        by_name = {table.name: table for table in tables}
        self.assertEqual(
            [row.get("adsh") for row in by_name["sub"].rows],
            ["0000000123-24-000001"],
        )
        self.assertEqual(len(by_name["num"].rows), 2)
        self.assertEqual(by_name["num"].rows[0].get("value"), "123456789")
        self.assertEqual(
            by_name["txt"].rows[0].get("value"), "Industrial components"
        )
        self.assertEqual(
            {row.get("tag") for row in by_name["tag"].rows},
            {"Revenue", "SegmentRevenue", "BusinessDescription"},
        )
        self.assertEqual(
            [row.get("dimh") for row in by_name["dim"].rows],
            ["0123456789abcdef0123456789abcdef"],
        )
        self.assertEqual(len(by_name["ren"].rows), 1)
        self.assertEqual(len(by_name["pre"].rows), 1)
        self.assertEqual(len(by_name["cal"].rows), 1)

    def test_filters_by_form_and_filing_date(self):
        tables, accession_count, warnings = self.parse(
            forms=("8-K",),
            start_date=date(2024, 3, 1),
            end_date=date(2024, 3, 1),
        )
        self.assertEqual(accession_count, 1)
        sub = next(table for table in tables if table.name == "sub")
        self.assertEqual(sub.rows[0].get("form"), "8-K")
        self.assertEqual(sub.rows[0].get("adsh"), "0000000123-24-000003")
        num = next(table for table in tables if table.name == "num")
        self.assertEqual(num.rows, ())
        self.assertEqual(warnings, ())

    def test_row_limit_is_reported_as_truncation(self):
        tables, _, warnings = self.parse(max_rows_per_table=1)
        num = next(table for table in tables if table.name == "num")
        self.assertEqual(len(num.rows), 1)
        self.assertTrue(num.truncated)
        self.assertTrue(any("NUM table row limit" in item for item in warnings))

    def test_missing_optional_tables_are_reported(self):
        output = io.BytesIO()
        with zipfile.ZipFile(output, "w", zipfile.ZIP_DEFLATED) as archive:
            archive.writestr(
                "sub.txt",
                "adsh\tcik\tform\tfiled\n"
                "0000000123-24-000001\t123\t10-K\t20240215\n",
            )
        tables, accession_count, warnings = (
            parse_sec_financial_statement_notes_archive(
                io.BytesIO(output.getvalue()), self.issuer
            )
        )
        self.assertEqual(accession_count, 1)
        self.assertEqual(len(tables), 8)
        self.assertTrue(
            any("missing the optional NUM table" in item for item in warnings)
        )

    def test_invalid_archive_rejected(self):
        with self.assertRaisesRegex(ValueError, "valid ZIP"):
            parse_sec_financial_statement_notes_archive(
                io.BytesIO(b"not a zip"), self.issuer
            )

    def test_archive_entry_and_uncompressed_byte_limits_are_enforced(self):
        with self.assertRaisesRegex(ValueError, "entries"):
            self.parse(max_archive_entries=1)
        with self.assertRaisesRegex(ValueError, "uncompressed size"):
            self.parse(max_uncompressed_bytes=10)

    def test_unsafe_archive_member_path_rejected(self):
        output = io.BytesIO()
        with zipfile.ZipFile(output, "w", zipfile.ZIP_DEFLATED) as archive:
            archive.writestr("../sub.txt", "adsh\tcik\tform\tfiled\n")
        with self.assertRaisesRegex(ValueError, "unsafe member path"):
            parse_sec_financial_statement_notes_archive(
                io.BytesIO(output.getvalue()), self.issuer
            )


if __name__ == "__main__":
    unittest.main()
