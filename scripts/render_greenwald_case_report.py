"""Render a deterministic Markdown report from a verified Greenwald case bundle."""

from __future__ import annotations

import argparse
import os
import sys
import tempfile
from pathlib import Path
from typing import Sequence

from quantmind.knowledge.greenwald_case_bundle import (
    load_greenwald_case_bundle_archive,
)
from quantmind.knowledge.greenwald_case_report import (
    render_greenwald_case_report,
)


def _write_atomically(destination: Path, content: str) -> None:
    """Replace a report file atomically after fully writing its contents."""
    destination.parent.mkdir(parents=True, exist_ok=True)
    temporary_path: str | None = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="w",
            encoding="utf-8",
            newline="",
            dir=destination.parent,
            prefix=f".{destination.name}.",
            suffix=".tmp",
            delete=False,
        ) as temporary:
            temporary_path = temporary.name
            temporary.write(content)
            temporary.flush()
            os.fsync(temporary.fileno())
        os.replace(temporary_path, destination)
        temporary_path = None
    finally:
        if temporary_path is not None:
            try:
                os.unlink(temporary_path)
            except FileNotFoundError:
                pass


def main(argv: Sequence[str] | None = None) -> int:
    """Verify an archive and render its report to stdout or a file."""
    parser = argparse.ArgumentParser(
        description=(
            "Render a deterministic Markdown report from a verified "
            "Greenwald case-bundle archive."
        )
    )
    parser.add_argument(
        "--input",
        required=True,
        type=Path,
        help="Path to a canonical Greenwald case-bundle JSON archive.",
    )
    parser.add_argument(
        "--output",
        type=Path,
        help="Optional Markdown output path; defaults to stdout.",
    )
    parser.add_argument(
        "--expected-case-sha256",
        help="Optional expected manifest SHA-256 to pin during import.",
    )
    args = parser.parse_args(argv)

    try:
        archive = load_greenwald_case_bundle_archive(
            args.input,
            expected_case_sha256=args.expected_case_sha256,
        )
        report = render_greenwald_case_report(archive)
        if args.output is None:
            sys.stdout.write(report)
        else:
            _write_atomically(args.output, report)
    except (OSError, ValueError) as error:
        parser.error(str(error))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
