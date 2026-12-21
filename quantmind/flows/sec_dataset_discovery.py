"""Discover bounded official SEC DERA period archives from SEC index pages."""

from __future__ import annotations

import re
from calendar import monthrange
from dataclasses import dataclass
from datetime import date, datetime
from html.parser import HTMLParser
from typing import Literal
from urllib.parse import urljoin, urlsplit

from quantmind.preprocess.sec_edgar import (
    SEC_FSN_DATASET_PATH,
    SEC_FORM13F_DATASET_PATH,
    SEC_INSIDER_TRANSACTIONS_PATH,
    SecEdgarClient,
    SecSource,
)

SecDatasetKind = Literal[
    "financial_statement_notes",
    "insider_transactions",
    "form13f",
]

SEC_DATASET_INDEX_URLS: dict[SecDatasetKind, str] = {
    "financial_statement_notes": (
        "https://www.sec.gov/data-research/sec-markets-data/"
        "financial-statement-notes-data-sets"
    ),
    "insider_transactions": (
        "https://www.sec.gov/data-research/sec-markets-data/"
        "insider-transactions-data-sets"
    ),
    "form13f": (
        "https://www.sec.gov/data-research/sec-markets-data/form-13f-data-sets"
    ),
}

_DATASET_PATHS: dict[SecDatasetKind, str] = {
    "financial_statement_notes": SEC_FSN_DATASET_PATH,
    "insider_transactions": SEC_INSIDER_TRANSACTIONS_PATH,
    "form13f": SEC_FORM13F_DATASET_PATH,
}


@dataclass(frozen=True, slots=True)
class SecDatasetArchiveDiscovery:
    """Selected SEC period archives and provenance for their index page."""

    dataset_kind: SecDatasetKind
    index_source: SecSource
    available_urls: tuple[str, ...]
    selected_urls: tuple[str, ...]
    start_date: date
    end_date: date
    warnings: tuple[str, ...]


class _ArchiveLinkParser(HTMLParser):
    """Extract href values from SEC data download pages."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.hrefs: list[str] = []

    def handle_starttag(
        self, tag: str, attrs: list[tuple[str, str | None]]
    ) -> None:
        if tag.casefold() != "a":
            return
        for key, value in attrs:
            if key.casefold() == "href" and value:
                self.hrefs.append(value.strip())


def _quarter_bounds(year: int, quarter: int) -> tuple[date, date]:
    if quarter not in {1, 2, 3, 4}:
        raise ValueError("quarter must be 1 through 4")
    month = (quarter - 1) * 3 + 1
    end_month = month + 2
    return date(year, month, 1), date(
        year, end_month, monthrange(year, end_month)[1]
    )


def _monthly_bounds(year: int, month: int) -> tuple[date, date]:
    if month < 1 or month > 12:
        raise ValueError("month must be 1 through 12")
    return date(year, month, 1), date(year, month, monthrange(year, month)[1])


def _period_for_archive(
    filename: str, dataset_kind: SecDatasetKind
) -> tuple[date, date] | None:
    """Parse known SEC ZIP filename periods without guessing unknown layouts."""
    if dataset_kind == "financial_statement_notes":
        monthly = re.fullmatch(r"(\d{4})_(\d{2})_notes\.zip", filename, re.I)
        if monthly:
            return _monthly_bounds(int(monthly.group(1)), int(monthly.group(2)))
        quarterly = re.fullmatch(r"(\d{4})q([1-4])_notes\.zip", filename, re.I)
        if quarterly:
            return _quarter_bounds(
                int(quarterly.group(1)), int(quarterly.group(2))
            )
        return None

    if dataset_kind == "insider_transactions":
        quarterly = re.fullmatch(
            r"(\d{4})q([1-4])_form345\.zip", filename, re.I
        )
        if quarterly:
            return _quarter_bounds(
                int(quarterly.group(1)), int(quarterly.group(2))
            )
        return None

    if dataset_kind == "form13f":
        ranged = re.fullmatch(
            r"(\d{1,2}[A-Za-z]{3}\d{4})-(\d{1,2}[A-Za-z]{3}\d{4})_form13f\.zip",
            filename,
            re.I,
        )
        if ranged:
            start = datetime.strptime(ranged.group(1), "%d%b%Y").date()
            end = datetime.strptime(ranged.group(2), "%d%b%Y").date()
            if start <= end:
                return start, end
            return None
        quarterly = re.fullmatch(r"(\d{4})q([1-4])_13f\.zip", filename, re.I)
        if quarterly:
            return _quarter_bounds(
                int(quarterly.group(1)), int(quarterly.group(2))
            )
        return None
    raise ValueError(f"Unsupported SEC dataset kind: {dataset_kind}")


def parse_sec_dataset_index_page(
    html: str,
    *,
    dataset_kind: SecDatasetKind,
    start_date: date,
    end_date: date,
    max_archives: int = 48,
) -> tuple[tuple[str, ...], tuple[str, ...], tuple[str, ...]]:
    """Parse official ZIP links, filter by inclusive period overlap, and cap results."""
    if start_date > end_date:
        raise ValueError("start_date must be on or before end_date")
    if max_archives < 1:
        raise ValueError("max_archives must be at least one")

    index_url = SEC_DATASET_INDEX_URLS[dataset_kind]
    path_prefix = _DATASET_PATHS[dataset_kind]
    parser = _ArchiveLinkParser()
    parser.feed(html)
    parser.close()

    candidates: list[tuple[date, date, str]] = []
    warnings: list[str] = []
    seen: set[str] = set()
    for href in parser.hrefs:
        absolute = urljoin(index_url, href)
        try:
            SecEdgarClient._validate_sec_dataset_url(
                absolute,
                path_prefix=path_prefix,
                dataset_name=dataset_kind.replace("_", " "),
            )
            parsed = urlsplit(absolute)
        except ValueError:
            continue
        canonical = f"https://{parsed.hostname}{parsed.path}"
        if canonical in seen:
            continue
        seen.add(canonical)
        filename = parsed.path.rsplit("/", 1)[-1]
        period = _period_for_archive(filename, dataset_kind)
        if period is None:
            warnings.append(
                f"Skipped SEC archive with an unrecognized period filename: {filename}"
            )
            continue
        period_start, period_end = period
        if period_end < start_date or period_start > end_date:
            continue
        candidates.append((period_start, period_end, canonical))

    candidates.sort(key=lambda item: (item[0], item[1], item[2]))
    available = tuple(item[2] for item in candidates)
    if len(candidates) > max_archives:
        warnings.append(
            f"SEC index exposed {len(candidates)} matching period archives; "
            f"selected the latest {max_archives}. Increase max_period_archives "
            "to widen this source's collection window."
        )
        candidates = candidates[-max_archives:]
    selected = tuple(item[2] for item in candidates)
    if not selected:
        warnings.append(
            f"No {dataset_kind.replace('_', ' ')} period archive matched "
            f"{start_date.isoformat()} through {end_date.isoformat()}."
        )
    return available, selected, tuple(dict.fromkeys(warnings))


async def discover_sec_dataset_archives(
    client: SecEdgarClient,
    *,
    dataset_kind: SecDatasetKind,
    start_date: date | None,
    end_date: date | None,
    max_archives: int = 48,
) -> SecDatasetArchiveDiscovery:
    """Fetch one official SEC data index and select only bounded period ZIPs.

    Automatic discovery requires both date bounds. This avoids silently
    downloading the entire multi-year SEC archive catalogue when a caller
    forgot to specify a collection window. Explicit dataset URLs remain a
    supported alternative in each source config.
    """
    if start_date is None or end_date is None:
        raise ValueError(
            "SEC dataset auto-discovery requires both start_date and end_date; "
            "otherwise provide explicit dataset_urls."
        )
    index_url = SEC_DATASET_INDEX_URLS[dataset_kind]
    html, source = await client.get_text(index_url)
    available, selected, warnings = parse_sec_dataset_index_page(
        html,
        dataset_kind=dataset_kind,
        start_date=start_date,
        end_date=end_date,
        max_archives=max_archives,
    )
    return SecDatasetArchiveDiscovery(
        dataset_kind=dataset_kind,
        index_source=source,
        available_urls=available,
        selected_urls=selected,
        start_date=start_date,
        end_date=end_date,
        warnings=warnings,
    )


__all__ = [
    "SEC_DATASET_INDEX_URLS",
    "SecDatasetArchiveDiscovery",
    "SecDatasetKind",
    "discover_sec_dataset_archives",
    "parse_sec_dataset_index_page",
]
