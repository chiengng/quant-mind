"""Configuration validation for SEC collection."""

import unittest
from datetime import date

from pydantic import ValidationError

from quantmind.configs.sec_edgar import (
    SecFilingArchiveCfg,
    SecFilingDocumentsCfg,
    SecFinancialsCfg,
    SecInlineXbrlCfg,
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


class SecFilingDocumentsCfgTests(unittest.TestCase):
    def test_document_limits_have_safe_defaults(self):
        cfg = SecFilingDocumentsCfg(user_agent="QuantMind ops@example.org")
        self.assertEqual(cfg.max_documents, 3)
        self.assertEqual(cfg.max_document_bytes, 30_000_000)

    def test_document_limits_are_bounded(self):
        with self.assertRaises(ValidationError):
            SecFilingDocumentsCfg(
                user_agent="QuantMind ops@example.org", max_documents=26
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
                user_agent="QuantMind ops@example.org", max_documents=11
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
