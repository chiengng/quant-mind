"""Offline tests for SEC Form 345 and Form 13F archive parsing."""

import io
import unittest
import zipfile
from datetime import date

from quantmind.preprocess.sec_edgar import SecIssuer
from quantmind.preprocess.sec_ownership_datasets import (
    normalize_cusips,
    parse_sec_form13f_archive,
    parse_sec_insider_transactions_archive,
)

INSIDER_ACCESSION = "0000000123-24-000001"
OTHER_ACCESSION = "0000000456-24-000002"
CUSIP_APPLE = "037833100"
CUSIP_OTHER = "594918104"


def _zip_tables(tables: dict[str, str]) -> bytes:
    output = io.BytesIO()
    with zipfile.ZipFile(output, "w", zipfile.ZIP_DEFLATED) as archive:
        for name, value in tables.items():
            archive.writestr(name, value)
    return output.getvalue()


def _insider_zip() -> bytes:
    return _zip_tables(
        {
            "SUBMISSION.tsv": (
                "ACCESSION_NUMBER\tFILING_DATE\tPERIOD_OF_REPORT\t"
                "DATE_OF_ORIG_SUB\tDOCUMENT_TYPE\tISSUERCIK\tISSUERNAME\t"
                "ISSUERTRADINGSYMBOL\tAFF10B5ONE\n"
                f"{INSIDER_ACCESSION}\t15-FEB-2024\t14-FEB-2024\t"
                "\t4\t123\tExample Corp\tEXM\t1\n"
                f"{OTHER_ACCESSION}\t16-FEB-2024\t15-FEB-2024\t"
                "\t4\t456\tOther Corp\tOTH\t0\n"
                "0000000123-24-000003\t01-MAR-2024\t28-FEB-2024\t"
                "15-FEB-2024\t4/A\t123\tExample Corp\tEXM\t0\n"
            ),
            "REPORTINGOWNER.tsv": (
                "ACCESSION_NUMBER\tRPTOWNERCIK\tRPTOWNERNAME\t"
                "RPTOWNER_RELATIONSHIP\tRPTOWNER_TITLE\n"
                f"{INSIDER_ACCESSION}\t9001\tJane Director\tDIRECTOR\tDirector\n"
                f"{OTHER_ACCESSION}\t9002\tOther Owner\tOFFICER\tCEO\n"
            ),
            "NONDERIV_TRANS.tsv": (
                "ACCESSION_NUMBER\tNONDERIV_TRANS_SK\tSECURITY_TITLE\t"
                "TRANS_DATE\tTRANS_CODE\tTRANS_SHARES\tTRANS_PRICEPERSHARE\n"
                f"{INSIDER_ACCESSION}\t1\tCommon Stock\t14-FEB-2024\tP\t"
                "1000\t150.2500\n"
                f"{OTHER_ACCESSION}\t1\tOther Corp Stock\t15-FEB-2024\tS\t"
                "250\t22.5000\n"
            ),
            "NONDERIV_HOLDING.tsv": (
                "ACCESSION_NUMBER\tNONDERIV_HOLDING_SK\tSECURITY_TITLE\t"
                "SHRS_OWND_FOLLOWNG_TRANS\n"
                f"{INSIDER_ACCESSION}\t1\tCommon Stock\t9000\n"
            ),
            "DERIV_TRANS.tsv": (
                "ACCESSION_NUMBER\tDERIV_TRANS_SK\tSECURITY_TITLE\t"
                "TRANS_DATE\tTRANS_CODE\n"
                f"{INSIDER_ACCESSION}\t1\tOption\t14-FEB-2024\tM\n"
            ),
            "DERIV_HOLDING.tsv": (
                "ACCESSION_NUMBER\tDERIV_HOLDING_SK\tSECURITY_TITLE\n"
                f"{INSIDER_ACCESSION}\t1\tOption\n"
            ),
            "FOOTNOTES.tsv": (
                "ACCESSION_NUMBER\tFOOTNOTE_ID\tFOOTNOTE_TEXT\n"
                f"{INSIDER_ACCESSION}\t1\tAutomatic sale pursuant to plan\n"
            ),
            "OWNER_SIGNATURE.tsv": (
                "ACCESSION_NUMBER\tOWNERSIGNATURENAME\tSIGNATUREDATE\n"
                f"{INSIDER_ACCESSION}\tJane Director\t15-FEB-2024\n"
            ),
        }
    )


def _form13f_zip() -> bytes:
    return _zip_tables(
        {
            "SUBMISSION.tsv": (
                "ACCESSION_NUMBER\tFILING_DATE\tSUBMISSIONTYPE\tCIK\t"
                "PERIODOFREPORT\n"
                f"{INSIDER_ACCESSION}\t15-FEB-2024\t13F-HR\t9001\t"
                "31-DEC-2023\n"
                f"{OTHER_ACCESSION}\t16-FEB-2024\t13F-HR\t9002\t"
                "31-DEC-2023\n"
                "0000000789-24-000003\t20-FEB-2024\t13F-HR/A\t9003\t"
                "31-DEC-2023\n"
            ),
            "COVERPAGE.tsv": (
                "ACCESSION_NUMBER\tFILINGMANAGER_NAME\tISAMENDMENT\n"
                f"{INSIDER_ACCESSION}\tExample Capital\t0\n"
                f"{OTHER_ACCESSION}\tOther Capital\t0\n"
            ),
            "OTHERMANAGER.tsv": (
                "ACCESSION_NUMBER\tOTHERMANAGER_SK\tCIK\tNAME\n"
                f"{INSIDER_ACCESSION}\t1\t9009\tSubadviser LLC\n"
            ),
            "SIGNATURE.tsv": (
                "ACCESSION_NUMBER\tNAME\tTITLE\tSIGNATURE\n"
                f"{INSIDER_ACCESSION}\tAlex Manager\tCFO\tAlex Manager\n"
            ),
            "SUMMARYPAGE.tsv": (
                "ACCESSION_NUMBER\tTABLEENTRYTOTAL\tTABLEVALUETOTAL\n"
                f"{INSIDER_ACCESSION}\t2\t12000\n"
                f"{OTHER_ACCESSION}\t1\t5000\n"
            ),
            "OTHERMANAGER2.tsv": (
                "ACCESSION_NUMBER\tSEQUENCENUMBER\tCIK\tNAME\n"
                f"{INSIDER_ACCESSION}\t1\t9009\tSubadviser LLC\n"
            ),
            "INFOTABLE.tsv": (
                "ACCESSION_NUMBER\tINFOTABLE_SK\tNAMEOFISSUER\tTITLEOFCLASS\t"
                "CUSIP\tVALUE\tSSHPRNAMT\tSSHPRNAMTTYPE\tPUTCALL\t"
                "INVESTMENTDISCRETION\tOTHERMANAGER\tVOTING_AUTH_SOLE\t"
                "VOTING_AUTH_SHARED\tVOTING_AUTH_NONE\n"
                f"{INSIDER_ACCESSION}\t1\tApple Inc\tCOM\t{CUSIP_APPLE}\t"
                "10000\t50000\tSH\t\tSOLE\t\t50000\t0\t0\n"
                f"{INSIDER_ACCESSION}\t2\tMicrosoft Corp\tCOM\t{CUSIP_OTHER}\t"
                "2000\t1000\tSH\t\tSOLE\t\t1000\t0\t0\n"
                f"{OTHER_ACCESSION}\t1\tMicrosoft Corp\tCOM\t{CUSIP_OTHER}\t"
                "5000\t2500\tSH\t\tSOLE\t\t2500\t0\t0\n"
                "0000000789-24-000003\t1\tApple Inc\tCOM\t"
                f"{CUSIP_APPLE}\t12000\t60000\tSH\t\tSOLE\t\t"
                "60000\t0\t0\n"
            ),
        }
    )


class SecInsiderTransactionsParserTests(unittest.TestCase):
    def setUp(self):
        self.archive = _insider_zip()
        self.issuer = SecIssuer(cik="0000000123", name="Example Corp")

    def parse(self, **kwargs):
        return parse_sec_insider_transactions_archive(
            io.BytesIO(self.archive), self.issuer, **kwargs
        )

    def test_filters_by_issuer_and_joins_all_accession_tables(self):
        tables, accession_count, warnings = self.parse()

        self.assertEqual(accession_count, 2)
        self.assertEqual(warnings, ())
        by_name = {table.name: table for table in tables}
        submission = by_name["submission"]
        self.assertEqual(
            {row.get("accession_number") for row in submission.rows},
            {INSIDER_ACCESSION, "0000000123-24-000003"},
        )
        self.assertEqual(submission.rows[0].get("aff10b5one"), "1")
        self.assertEqual(
            by_name["reportingowner"].rows[0].get("rptownername"),
            "Jane Director",
        )
        transaction = by_name["nonderiv_trans"].rows[0]
        self.assertEqual(transaction.get("trans_pricepershare"), "150.2500")
        self.assertEqual(transaction.get("trans_shares"), "1000")
        self.assertEqual(len(by_name["nonderiv_holding"].rows), 1)
        self.assertEqual(len(by_name["deriv_trans"].rows), 1)
        self.assertEqual(len(by_name["deriv_holding"].rows), 1)
        self.assertEqual(
            by_name["footnotes"].rows[0].get("footnote_text"),
            "Automatic sale pursuant to plan",
        )
        self.assertEqual(len(by_name["owner_signature"].rows), 1)

    def test_filters_by_form_and_filing_date(self):
        tables, accession_count, _ = self.parse(
            forms=("4/A",),
            start_date=date(2024, 3, 1),
            end_date=date(2024, 3, 1),
        )
        self.assertEqual(accession_count, 1)
        self.assertEqual(
            tables[0].rows[0].get("accession_number"),
            "0000000123-24-000003",
        )
        self.assertEqual(tables[0].rows[0].get("document_type"), "4/A")
        self.assertEqual(tables[2].rows, ())

    def test_row_limit_reports_truncation(self):
        tables, _, warnings = self.parse(max_rows_per_table=1)
        self.assertTrue(tables[0].truncated)
        self.assertTrue(
            any("SUBMISSION table row limit" in x for x in warnings)
        )

    def test_missing_optional_tables_are_reported(self):
        raw = _zip_tables(
            {
                "SUBMISSION.tsv": (
                    "ACCESSION_NUMBER\tISSUERCIK\tDOCUMENT_TYPE\tFILING_DATE\n"
                    f"{INSIDER_ACCESSION}\t123\t4\t15-FEB-2024\n"
                )
            }
        )
        tables, accession_count, warnings = (
            parse_sec_insider_transactions_archive(io.BytesIO(raw), self.issuer)
        )
        self.assertEqual(accession_count, 1)
        self.assertEqual(len(tables), 8)
        self.assertTrue(
            any("missing the optional REPORTINGOWNER" in x for x in warnings)
        )

    def test_invalid_archive_and_limits_are_rejected(self):
        with self.assertRaisesRegex(ValueError, "valid ZIP"):
            parse_sec_insider_transactions_archive(
                io.BytesIO(b"not zip"), self.issuer
            )
        with self.assertRaisesRegex(ValueError, "entries"):
            self.parse(max_archive_entries=1)
        with self.assertRaisesRegex(ValueError, "uncompressed size"):
            self.parse(max_uncompressed_bytes=10)


class SecForm13FParserTests(unittest.TestCase):
    def setUp(self):
        self.archive = _form13f_zip()

    def parse(self, **kwargs):
        return parse_sec_form13f_archive(
            io.BytesIO(self.archive), (CUSIP_APPLE,), **kwargs
        )

    def test_filters_cusip_then_joins_relevant_manager_tables(self):
        tables, accession_count, warnings = self.parse()

        self.assertEqual(accession_count, 2)
        self.assertEqual(warnings, ())
        by_name = {table.name: table for table in tables}
        self.assertEqual(len(by_name["infotable"].rows), 2)
        self.assertTrue(
            all(
                row.get("cusip") == CUSIP_APPLE
                for row in by_name["infotable"].rows
            )
        )
        self.assertEqual(
            {row.get("accession_number") for row in by_name["submission"].rows},
            {INSIDER_ACCESSION, "0000000789-24-000003"},
        )
        self.assertEqual(
            by_name["coverpage"].rows[0].get("filingmanager_name"),
            "Example Capital",
        )
        self.assertEqual(
            by_name["othermanager"].rows[0].get("name"), "Subadviser LLC"
        )
        self.assertEqual(
            by_name["signature"].rows[0].get("name"), "Alex Manager"
        )
        self.assertEqual(
            by_name["summarypage"].rows[0].get("tablevaluetotal"), "12000"
        )
        self.assertEqual(by_name["infotable"].rows[0].get("value"), "10000")
        self.assertEqual(by_name["infotable"].rows[0].get("sshprnamt"), "50000")

    def test_supports_signatureblock_table_name_alias(self):
        tables = {
            "SUBMISSION.tsv": (
                "ACCESSION_NUMBER\tFILING_DATE\tSUBMISSIONTYPE\tCIK\n"
                f"{INSIDER_ACCESSION}\t15-FEB-2024\t13F-HR\t9001\n"
            ),
            "SIGNATUREBLOCK.tsv": (
                f"ACCESSION_NUMBER\tNAME\n{INSIDER_ACCESSION}\tManager\n"
            ),
            "INFOTABLE.tsv": (
                f"ACCESSION_NUMBER\tCUSIP\n{INSIDER_ACCESSION}\t{CUSIP_APPLE}\n"
            ),
        }
        parsed, count, _ = parse_sec_form13f_archive(
            io.BytesIO(_zip_tables(tables)), (CUSIP_APPLE,)
        )
        self.assertEqual(count, 1)
        signature = next(table for table in parsed if table.name == "signature")
        self.assertEqual(signature.rows[0].get("name"), "Manager")

    def test_form_and_filing_date_filtering(self):
        tables, accession_count, warnings = self.parse(
            forms=("13F-HR/A",),
            start_date=date(2024, 2, 20),
            end_date=date(2024, 2, 20),
        )
        self.assertEqual(accession_count, 1)
        self.assertEqual(
            tables[0].rows[0].get("accession_number"),
            "0000000789-24-000003",
        )
        self.assertEqual(tables[1].rows, ())
        self.assertEqual(len(tables[-1].rows), 1)

    def test_infotable_row_limit_is_reported(self):
        archive = _zip_tables(
            {
                "SUBMISSION.tsv": (
                    "ACCESSION_NUMBER\\tFILING_DATE\\tSUBMISSIONTYPE\\tCIK\\n"
                    f"{INSIDER_ACCESSION}\\t15-FEB-2024\\t13F-HR\\t9001\\n"
                ),
                "INFOTABLE.tsv": (
                    "ACCESSION_NUMBER\\tCUSIP\\n"
                    f"{INSIDER_ACCESSION}\\t{CUSIP_APPLE}\\n"
                    f"{INSIDER_ACCESSION}\\t{CUSIP_APPLE}\\n"
                ),
            }
        )
        tables, _, warnings = parse_sec_form13f_archive(
            io.BytesIO(archive), (CUSIP_APPLE,), max_rows_per_table=1
        )
        infotable = next(table for table in tables if table.name == "infotable")
        self.assertEqual(len(infotable.rows), 1)
        self.assertTrue(infotable.truncated)
        self.assertTrue(
            any("INFOTABLE matching-row limit" in x for x in warnings)
        )

    def test_rejects_bad_cusips_and_missing_infotable(self):
        with self.assertRaisesRegex(ValueError, "nine letters or digits"):
            normalize_cusips(("123",))
        with self.assertRaisesRegex(ValueError, "string IDs"):
            normalize_cusips((123,))  # type: ignore[arg-type]
        with self.assertRaisesRegex(ValueError, "required INFOTABLE"):
            parse_sec_form13f_archive(
                io.BytesIO(
                    _zip_tables(
                        {
                            "SUBMISSION.tsv": (
                                "ACCESSION_NUMBER\tSUBMISSIONTYPE\n"
                                f"{INSIDER_ACCESSION}\t13F-HR\n"
                            )
                        }
                    )
                ),
                (CUSIP_APPLE,),
            )

    def test_invalid_archive_and_limits_are_rejected(self):
        with self.assertRaisesRegex(ValueError, "valid ZIP"):
            parse_sec_form13f_archive(io.BytesIO(b"not zip"), (CUSIP_APPLE,))
        with self.assertRaisesRegex(ValueError, "entries"):
            self.parse(max_archive_entries=1)
        with self.assertRaisesRegex(ValueError, "uncompressed size"):
            self.parse(max_uncompressed_bytes=10)


if __name__ == "__main__":
    unittest.main()
