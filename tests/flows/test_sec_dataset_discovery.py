"""Tests for bounded discovery of the SEC's official DERA period archives."""

from datetime import date

import pytest

from quantmind.flows.sec_dataset_discovery import (
    discover_sec_dataset_archives,
    parse_sec_dataset_index_page,
)
from quantmind.preprocess.sec_edgar import SecSource


def _link(url: str) -> str:
    return f'<a href="{url}">download</a>'


def test_fsn_discovery_filters_monthly_and_quarterly_archives_by_date():
    html = "".join(
        (
            _link(
                "/files/dera/data/financial-statement-notes-data-sets/"
                "2026_11_notes.zip"
            ),
            _link(
                "/files/dera/data/financial-statement-notes-data-sets/"
                "2025q3_notes.zip"
            ),
            _link(
                "/files/dera/data/financial-statement-notes-data-sets/"
                "2024q4_notes.zip"
            ),
            _link(
                "https://example.com/2026_11_notes.zip"
            ),
        )
    )
    available, selected, warnings = parse_sec_dataset_index_page(
        html,
        dataset_kind="financial_statement_notes",
        start_date=date(2025, 7, 1),
        end_date=date(2026, 12, 31),
    )

    assert available == (
        "https://www.sec.gov/files/dera/data/"
        "financial-statement-notes-data-sets/2025q3_notes.zip",
        "https://www.sec.gov/files/dera/data/"
        "financial-statement-notes-data-sets/2026_11_notes.zip",
    )
    assert selected == available
    assert warnings == ()


def test_insider_discovery_selects_quarterly_form345_archives():
    html = "".join(
        (
            _link(
                "/files/datastandardsinnovation/data/"
                "insider-transactions-data-sets/2026q3_form345.zip"
            ),
            _link(
                "/files/datastandardsinnovation/data/"
                "insider-transactions-data-sets/2025q4_form345.zip"
            ),
        )
    )
    _, selected, _ = parse_sec_dataset_index_page(
        html,
        dataset_kind="insider_transactions",
        start_date=date(2026, 1, 1),
        end_date=date(2026, 12, 31),
    )

    assert selected == (
        "https://www.sec.gov/files/datastandardsinnovation/data/"
        "insider-transactions-data-sets/2026q3_form345.zip",
    )


def test_form13f_discovery_supports_current_range_and_legacy_quarter_names():
    html = "".join(
        (
            _link(
                "/files/datastandardsinnovation/data/form-13f-data-sets/"
                "01sep2026-30nov2026_form13f.zip"
            ),
            _link(
                "/files/datastandardsinnovation/data/form-13f-data-sets/"
                "2023q4_13f.zip"
            ),
        )
    )
    _, selected, _ = parse_sec_dataset_index_page(
        html,
        dataset_kind="form13f",
        start_date=date(2026, 9, 1),
        end_date=date(2026, 11, 30),
    )

    assert selected == (
        "https://www.sec.gov/files/datastandardsinnovation/data/"
        "form-13f-data-sets/01sep2026-30nov2026_form13f.zip",
    )


def test_discovery_rejects_reversed_period_and_caps_archive_count():
    html = "".join(
        _link(
            "/files/dera/data/financial-statement-notes-data-sets/"
            f"{year}_{month:02d}_notes.zip"
        )
        for year, month in ((2025, 10), (2025, 11), (2025, 12))
    )
    _, selected, warnings = parse_sec_dataset_index_page(
        html,
        dataset_kind="financial_statement_notes",
        start_date=date(2025, 1, 1),
        end_date=date(2025, 12, 31),
        max_archives=2,
    )

    assert selected == (
        "https://www.sec.gov/files/dera/data/"
        "financial-statement-notes-data-sets/2025_11_notes.zip",
        "https://www.sec.gov/files/dera/data/"
        "financial-statement-notes-data-sets/2025_12_notes.zip",
    )
    assert any("selected the latest 2" in warning for warning in warnings)


@pytest.mark.asyncio
async def test_auto_discovery_retains_index_page_provenance():
    source = SecSource(
        url="https://www.sec.gov/data-research/sec-markets-data/"
        "insider-transactions-data-sets",
        sha256="a" * 64,
        retrieved_at="2026-12-20T10:00:00+00:00",
    )
    html = _link(
        "/files/datastandardsinnovation/data/"
        "insider-transactions-data-sets/2026q3_form345.zip"
    )

    class FakeClient:
        async def get_text(self, url: str) -> tuple[str, SecSource]:
            assert url == source.url
            return html, source

    result = await discover_sec_dataset_archives(
        FakeClient(),  # type: ignore[arg-type]
        dataset_kind="insider_transactions",
        start_date=date(2026, 1, 1),
        end_date=date(2026, 12, 31),
    )
    assert result.index_source is source
    assert result.selected_urls == (
        "https://www.sec.gov/files/datastandardsinnovation/data/"
        "insider-transactions-data-sets/2026q3_form345.zip",
    )


@pytest.mark.asyncio
async def test_auto_discovery_requires_a_bounded_date_window():
    with pytest.raises(ValueError, match="requires both start_date and end_date"):
        await discover_sec_dataset_archives(
            object(),  # type: ignore[arg-type]
            dataset_kind="financial_statement_notes",
            start_date=None,
            end_date=date(2026, 12, 31),
        )
