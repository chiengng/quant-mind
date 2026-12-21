"""Configuration validation for SEC collection."""

import unittest
from datetime import date

from pydantic import ValidationError

from quantmind.configs.sec_edgar import (
    SecFilingArchiveCfg,
    SecFilingDocumentsCfg,
    SecFinancialsCfg,
    SecFinancialStatementNotesCfg,
    SecForm13FCfg,
    SecInlineXbrlCfg,
    SecInsiderTransactionsCfg,
    SecTaxonomyCfg,
    SecXbrlInstanceCfg,
)


class SecFinancialsCfgTests(unittest.TestCase):
    def test_valid_contact_user_agent_and_dates(self):
        cfg = SecFinancialsCfg(
            user_agent="QuantMind research ops@example.org",
            start_date=date(2020, 1, 1),
            end_date=date(2024, 12, 31),
        )
        self.assertEqual(cfg.min_request_interval_seconds, 0.12)

    def test_greenwald_research_forms_are_accepted(self):
        forms = (
            "8-K",
            "DEF 14A",
            "4",
            "SC 13D",
            "SC 13G",
            "13F-HR",
            "6-K",
        )
        cfg = SecFinancialsCfg(
            user_agent="QuantMind research ops@example.org",
            forms=forms,
        )
        self.assertEqual(cfg.forms, forms)

    def test_capital_structure_and_transaction_forms_are_accepted(self):
        forms = (
            "S-1",
            "S-3",
            "S-4",
            "S-8",
            "F-1",
            "F-3",
            "F-4",
            "424B3",
            "424B5",
            "FWP",
            "144",
            "8-A",
            "8-A12B",
            "8-A12G",
            "10-12B",
            "11-K",
            "SC TO-T",
            "SC TO-I",
            "SC 14D9",
            "SC 13E3",
            "DEFM14A",
            "PREM14A",
        )
        cfg = SecFilingDocumentsCfg(
            user_agent="QuantMind research ops@example.org",
            forms=forms,
        )
        self.assertEqual(cfg.forms, forms)

    def test_unrecognized_form_rejected(self):
        with self.assertRaises(ValidationError):
            SecFinancialsCfg(
                user_agent="QuantMind ops@example.org",
                forms=("NOT-A-SEC-FORM",),
            )

    def test_missing_contact_rejected(self):
        with self.assertRaises(ValidationError):
            SecFinancialsCfg(user_agent="QuantMind no contact supplied")

    def test_invalid_date_range_rejected(self):
        with self.assertRaises(ValidationError):
            SecFinancialsCfg(
                user_agent="QuantMind ops@example.org",
                start_date=date(2024, 1, 1),
                end_date=date(2023, 1, 1),
            )

    def test_rate_limit_floor_enforced(self):
        with self.assertRaises(ValidationError):
            SecFinancialsCfg(
                user_agent="QuantMind ops@example.org",
                min_request_interval_seconds=0.01,
            )


class SecFinancialStatementNotesCfgTests(unittest.TestCase):
    URL = (
        "https://www.sec.gov/files/dera/data/"
        "financial-statement-notes-data-sets/2026_11_notes.zip"
    )

    def test_empty_dataset_urls_enable_sec_archive_discovery(self):
        cfg = SecFinancialStatementNotesCfg(
            user_agent="QuantMind config test@example.org",
            dataset_urls=(),
            start_date=date(2025, 1, 1),
            end_date=date(2026, 12, 31),
        )
        self.assertEqual(cfg.dataset_urls, ())
        self.assertEqual(cfg.max_period_archives, 96)

    def test_dataset_config_accepts_official_sec_archive(self):
        cfg = SecFinancialStatementNotesCfg(
            user_agent="QuantMind config test@example.org",
            dataset_urls=(self.URL,),
        )
        self.assertEqual(cfg.dataset_urls, (self.URL,))
        self.assertEqual(cfg.max_dataset_bytes, 800_000_000)
        self.assertEqual(cfg.max_dataset_entries, 32)
        self.assertEqual(cfg.max_rows_per_table, 250_000)

    def test_dataset_config_rejects_non_sec_or_non_zip_urls(self):
        invalid_urls = (
            "https://example.com/data.zip",
            "http://www.sec.gov/files/dera/data/financial-statement-notes-data-sets/a.zip",
            "https://www.sec.gov/Archives/edgar/data/1/a.zip",
            "https://www.sec.gov/files/dera/data/financial-statement-notes-data-sets/a.csv",
            "https://www.sec.gov/files/dera/data/financial-statement-notes-data-sets/a.zip?download=1",
            "https://www.sec.gov/files/dera/data/financial-statement-notes-data-sets/../a.zip",
            "https://www.sec.gov/files/dera/data/financial-statement-notes-data-sets/%2e%2e/a.zip",
        )
        for url in invalid_urls:
            with self.subTest(url=url):
                with self.assertRaises(ValidationError):
                    SecFinancialStatementNotesCfg(
                        user_agent="QuantMind config test@example.org",
                        dataset_urls=(url,),
                    )

    def test_dataset_config_rejects_duplicate_urls_and_unbounded_limits(self):
        with self.assertRaises(ValidationError):
            SecFinancialStatementNotesCfg(
                user_agent="QuantMind config test@example.org",
                dataset_urls=(self.URL, self.URL),
            )
        with self.assertRaises(ValidationError):
            SecFinancialStatementNotesCfg(
                user_agent="QuantMind config test@example.org",
                dataset_urls=(self.URL,),
                max_dataset_bytes=1_000_000_001,
            )


class SecOwnershipDatasetCfgTests(unittest.TestCase):
    INSIDER_URL = (
        "https://www.sec.gov/files/datastandardsinnovation/data/"
        "insider-transactions-data-sets/2026q3_form345.zip"
    )
    FORM13F_URL = (
        "https://www.sec.gov/files/datastandardsinnovation/data/"
        "form-13f-data-sets/01sep2026-30nov2026_form13f.zip"
    )

    def test_empty_insider_and_13f_urls_enable_discovery(self):
        insider = SecInsiderTransactionsCfg(
            user_agent="QuantMind config test@example.org",
            dataset_urls=(),
            start_date=date(2025, 1, 1),
            end_date=date(2026, 12, 31),
        )
        form13f = SecForm13FCfg(
            user_agent="QuantMind config test@example.org",
            dataset_urls=(),
            start_date=date(2025, 1, 1),
            end_date=date(2026, 12, 31),
        )
        self.assertEqual(insider.dataset_urls, ())
        self.assertEqual(form13f.dataset_urls, ())
        self.assertEqual(insider.max_period_archives, 96)
        self.assertEqual(form13f.max_period_archives, 96)

    def test_insider_config_accepts_official_archive_and_forms(self):
        cfg = SecInsiderTransactionsCfg(
            user_agent="QuantMind config test@example.org",
            dataset_urls=(self.INSIDER_URL,),
        )
        self.assertEqual(cfg.dataset_urls, (self.INSIDER_URL,))
        self.assertEqual(cfg.forms, ("3", "3/A", "4", "4/A", "5", "5/A"))
        self.assertEqual(cfg.max_dataset_bytes, 50_000_000)

    def test_13f_config_accepts_official_archive_and_forms(self):
        cfg = SecForm13FCfg(
            user_agent="QuantMind config test@example.org",
            dataset_urls=(self.FORM13F_URL,),
        )
        self.assertEqual(cfg.dataset_urls, (self.FORM13F_URL,))
        self.assertEqual(cfg.forms, ("13F-HR", "13F-HR/A"))
        self.assertEqual(cfg.max_dataset_bytes, 250_000_000)

    def test_ownership_configs_reject_wrong_host_protocol_and_path(self):
        bad_urls = (
            "https://example.com/files/datastandardsinnovation/data/"
            "insider-transactions-data-sets/2026q3_form345.zip",
            "http://www.sec.gov/files/datastandardsinnovation/data/"
            "insider-transactions-data-sets/2026q3_form345.zip",
            "https://www.sec.gov/Archives/edgar/data/1/2026q3_form345.zip",
            "https://www.sec.gov/files/datastandardsinnovation/data/"
            "form-13f-data-sets/../2026q3_form345.zip",
            "https://www.sec.gov/files/datastandardsinnovation/data/"
            "form-13f-data-sets/2026q3_form345.csv",
            "https://www.sec.gov/files/datastandardsinnovation/data/"
            "form-13f-data-sets/2026q3_form345.zip?download=1",
        )
        for url in bad_urls:
            with self.subTest(url=url):
                cfg_type = (
                    SecInsiderTransactionsCfg
                    if "insider-transactions" in url
                    else SecForm13FCfg
                )
                with self.assertRaises(ValidationError):
                    cfg_type(
                        user_agent="QuantMind config test@example.org",
                        dataset_urls=(url,),
                    )

    def test_ownership_configs_reject_duplicates_and_oversized_limits(self):
        with self.assertRaises(ValidationError):
            SecInsiderTransactionsCfg(
                user_agent="QuantMind config test@example.org",
                dataset_urls=(self.INSIDER_URL, self.INSIDER_URL),
            )
        with self.assertRaises(ValidationError):
            SecForm13FCfg(
                user_agent="QuantMind config test@example.org",
                dataset_urls=(self.FORM13F_URL,),
                max_dataset_bytes=500_000_001,
            )


class SecFilingDocumentsCfgTests(unittest.TestCase):
    def test_document_limits_have_safe_defaults(self):
        cfg = SecFilingDocumentsCfg(user_agent="QuantMind ops@example.org")
        self.assertEqual(cfg.max_documents, 3)
        self.assertEqual(cfg.max_document_bytes, 30_000_000)
        self.assertEqual(
            SecFilingDocumentsCfg.model_fields["max_documents"].metadata[-1].le,
            1_000,
        )

    def test_document_limits_are_bounded(self):
        with self.assertRaises(ValidationError):
            SecFilingDocumentsCfg(
                user_agent="QuantMind ops@example.org", max_documents=1_001
            )
        with self.assertRaises(ValidationError):
            SecFilingDocumentsCfg(
                user_agent="QuantMind ops@example.org", max_document_bytes=0
            )


class SecInlineXbrlCfgTests(unittest.TestCase):
    def test_inline_document_limit_defaults_to_one(self):
        cfg = SecInlineXbrlCfg(user_agent="QuantMind ops@example.org")
        self.assertEqual(cfg.max_documents, 1)
        self.assertEqual(cfg.max_document_bytes, 30_000_000)

    def test_inline_document_limit_is_bounded(self):
        with self.assertRaises(ValidationError):
            SecInlineXbrlCfg(
                user_agent="QuantMind ops@example.org", max_documents=1_001
            )


class SecFilingArchiveCfgTests(unittest.TestCase):
    def test_archive_limits_have_bounded_defaults(self):
        cfg = SecFilingArchiveCfg(user_agent="QuantMind ops@example.org")
        self.assertEqual(cfg.max_documents, 1)
        self.assertEqual(cfg.max_artifacts, 250)
        self.assertEqual(cfg.max_manifest_entries, 5_000)
        self.assertEqual(cfg.max_artifact_bytes, 30_000_000)
        self.assertEqual(cfg.max_total_artifact_bytes, 200_000_000)
        self.assertTrue(cfg.retain_raw_content)

    def test_archive_limits_reject_unbounded_values(self):
        for values in (
            {"max_documents": 11},
            {"max_artifacts": 501},
            {"max_manifest_entries": 10_001},
            {"max_artifact_bytes": 100_000_001},
            {"max_total_artifact_bytes": 500_000_001},
            {"max_archive_entries": 5_001},
            {"max_archive_uncompressed_bytes": 500_000_001},
        ):
            with self.subTest(values=values):
                with self.assertRaises(ValidationError):
                    SecFilingArchiveCfg(
                        user_agent="QuantMind ops@example.org", **values
                    )


class SecXbrlInstanceCfgTests(unittest.TestCase):
    def test_instance_limits_have_bounded_defaults(self):
        cfg = SecXbrlInstanceCfg(user_agent="QuantMind ops@example.org")
        self.assertEqual(cfg.max_documents, 1)
        self.assertEqual(cfg.max_instance_documents, 100)
        self.assertEqual(cfg.max_archive_entries, 2_000)

    def test_instance_count_limit_is_bounded(self):
        with self.assertRaises(ValidationError):
            SecXbrlInstanceCfg(
                user_agent="QuantMind ops@example.org",
                max_instance_documents=1_001,
            )


class SecTaxonomyCfgTests(unittest.TestCase):
    def test_taxonomy_limits_have_bounded_defaults(self):
        cfg = SecTaxonomyCfg(user_agent="QuantMind ops@example.org")
        self.assertEqual(cfg.max_documents, 1)
        self.assertEqual(cfg.max_taxonomy_documents, 50)
        self.assertEqual(cfg.max_taxonomy_document_bytes, 15_000_000)
        self.assertEqual(cfg.max_taxonomy_total_bytes, 100_000_000)

    def test_taxonomy_limits_are_bounded(self):
        for values in (
            {"max_taxonomy_documents": 101},
            {"max_taxonomy_document_bytes": 25_000_001},
            {"max_taxonomy_total_bytes": 150_000_001},
            {"max_taxonomy_total_bytes": 0},
        ):
            with self.subTest(values=values):
                with self.assertRaises(ValidationError):
                    SecTaxonomyCfg(
                        user_agent="QuantMind ops@example.org", **values
                    )


if __name__ == "__main__":
    unittest.main()
