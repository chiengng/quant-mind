"""Tests for the Greenwald case-report command-line entrypoint."""

import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from scripts.render_greenwald_case_report import main


class RenderGreenwaldCaseReportCliTests(unittest.TestCase):
    def test_writes_report_atomically_to_requested_path(self):
        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory) / "case.json"
            destination = Path(directory) / "reports" / "case.md"
            source.write_text("archive", encoding="utf-8")

            with (
                patch(
                    "scripts.render_greenwald_case_report."
                    "load_greenwald_case_bundle_archive"
                ) as load_archive,
                patch(
                    "scripts.render_greenwald_case_report."
                    "render_greenwald_case_report",
                    return_value="# Verified report\n",
                ),
            ):
                self.assertEqual(
                    main(
                        [
                            "--input",
                            str(source),
                            "--output",
                            str(destination),
                            "--expected-case-sha256",
                            "a" * 64,
                        ]
                    ),
                    0,
                )

            self.assertEqual(
                destination.read_text(encoding="utf-8"),
                "# Verified report\n",
            )
            load_archive.assert_called_once_with(
                source,
                expected_case_sha256="a" * 64,
            )

    def test_writes_report_to_stdout_when_output_is_omitted(self):
        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory) / "case.json"
            source.write_text("archive", encoding="utf-8")
            with (
                patch(
                    "scripts.render_greenwald_case_report."
                    "load_greenwald_case_bundle_archive"
                ),
                patch(
                    "scripts.render_greenwald_case_report."
                    "render_greenwald_case_report",
                    return_value="# Verified report\n",
                ),
                patch(\n                    "scripts.render_greenwald_case_report.sys.stdout"\n                ) as stdout,
            ):
                self.assertEqual(main(["--input", str(source)]), 0)
                stdout.write.assert_called_once_with("# Verified report\n")

    def test_rejects_archive_validation_errors(self):
        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory) / "case.json"
            source.write_text("archive", encoding="utf-8")
            with (
                patch(
                    "scripts.render_greenwald_case_report."
                    "load_greenwald_case_bundle_archive",
                    side_effect=ValueError("case hash mismatch"),
                ),
                self.assertRaises(SystemExit) as raised,
            ):
                main(["--input", str(source)])
            self.assertEqual(raised.exception.code, 2)


if __name__ == "__main__":
    unittest.main()
