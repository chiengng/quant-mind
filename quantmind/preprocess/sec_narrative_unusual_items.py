"""Discovery-only unusual-item leads from SEC filing narrative sections.

Text matches are source locators for analyst review. They do not establish
non-recurring status, accounting treatment, cash-flow effects, or adjustment
eligibility.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Literal

from quantmind.preprocess.sec_filing_narratives import SecFilingNarrativeSection

NarrativeUnusualItemCategory = Literal[
    "impairment",
    "restructuring",
    "litigation_or_settlement",
    "asset_disposal",
    "debt_extinguishment",
    "acquisition_cost",
    "discontinued_operations",
]

_PATTERNS: tuple[tuple[NarrativeUnusualItemCategory, re.Pattern[str]], ...] = (
    (
        "impairment",
        re.compile(
            r"\b(goodwill|asset|long-lived|intangible)?\s*impairment\b",
            re.IGNORECASE,
        ),
    ),
    (
        "restructuring",
        re.compile(
            r"\b(restructuring|reorganization|severance|facility closure)\b",
            re.IGNORECASE,
        ),
    ),
    (
        "litigation_or_settlement",
        re.compile(
            r"\b(litigation|legal settlement|settlement (charge|expense|cost))\b",
            re.IGNORECASE,
        ),
    ),
    (
        "asset_disposal",
        re.compile(
            r"\b(gain|loss) on (sale|disposal)|\b(disposal|divestiture) of (business|asset|property)\b",
            re.IGNORECASE,
        ),
    ),
    (
        "debt_extinguishment",
        re.compile(
            r"\b(extinguishment|early retirement|repurchase) of (debt|notes|bonds)\b",
            re.IGNORECASE,
        ),
    ),
    (
        "acquisition_cost",
        re.compile(
            r"\b(acquisition|integration|transaction) (related )?(cost|expense)s?\b",
            re.IGNORECASE,
        ),
    ),
    (
        "discontinued_operations",
        re.compile(r"\bdiscontinued operations?\b", re.IGNORECASE),
    ),
)


@dataclass(frozen=True, slots=True)
class SecNarrativeUnusualItemLead:
    """One narrative phrase match with its original filing section attached."""

    category: NarrativeUnusualItemCategory
    section: SecFilingNarrativeSection
    matched_terms: tuple[str, ...]
    excerpt: str
    excerpt_line_start: int
    excerpt_line_end: int
    warning: str


@dataclass(frozen=True, slots=True)
class SecNarrativeUnusualItemReview:
    """Narrative discovery leads and explicit coverage limitations."""

    leads: tuple[SecNarrativeUnusualItemLead, ...]
    section_count: int
    warnings: tuple[str, ...]


def _excerpt(
    text: str, start: int, end: int, *, radius: int = 180
) -> tuple[str, int, int]:
    """Return a bounded source excerpt and its line offsets within the section."""
    excerpt_start = max(0, start - radius)
    excerpt_end = min(len(text), end + radius)
    excerpt = text[excerpt_start:excerpt_end]
    line_start = text[:excerpt_start].count("\n")
    line_end = line_start + excerpt.count("\n")
    return excerpt, line_start, line_end


def index_sec_narrative_unusual_item_leads(
    sections: tuple[SecFilingNarrativeSection, ...],
) -> SecNarrativeUnusualItemReview:
    """Find unusual-item phrase leads without interpreting their accounting meaning.

    At most one lead per category/section is emitted. All matched phrases are
    retained, along with a bounded excerpt and the complete original section
    containing filing accession, section line range, URL and source hash.
    """
    leads: list[SecNarrativeUnusualItemLead] = []
    warnings: list[str] = [
        "Narrative phrase matches are discovery leads only; they do not prove an item is non-recurring, non-cash, material, or eligible for an earnings adjustment."
    ]
    for section in sections:
        for category, pattern in _PATTERNS:
            matches = tuple(pattern.finditer(section.text))
            if not matches:
                continue
            first = matches[0]
            excerpt, relative_start, relative_end = _excerpt(
                section.text, first.start(), first.end()
            )
            terms = tuple(
                dict.fromkeys(match.group(0).casefold() for match in matches)
            )
            leads.append(
                SecNarrativeUnusualItemLead(
                    category=category,
                    section=section,
                    matched_terms=terms,
                    excerpt=excerpt,
                    excerpt_line_start=section.line_start + relative_start,
                    excerpt_line_end=section.line_start + relative_end,
                    warning=(
                        "Review the full filing section and supporting notes. "
                        "A phrase may describe recurring operating costs, a risk, "
                        "a future possibility, or historical context rather than "
                        "a current-period unusual expense."
                    ),
                )
            )
    leads.sort(
        key=lambda item: (
            item.section.issuer_cik,
            item.section.filing_date,
            item.section.accession_number,
            item.section.section_order,
            item.category,
        )
    )
    if not sections:
        warnings.append(
            "No narrative sections were supplied; narrative unusual-item coverage is unknown, not evidence that unusual items were absent."
        )
    if not leads:
        warnings.append(
            "No narrow unusual-item phrases were found in the supplied narrative sections. Narrative-only disclosures outside the patterns or out-of-scope filings may still exist."
        )
    return SecNarrativeUnusualItemReview(
        leads=tuple(leads),
        section_count=len(sections),
        warnings=tuple(dict.fromkeys(warnings)),
    )


__all__ = [
    "NarrativeUnusualItemCategory",
    "SecNarrativeUnusualItemLead",
    "SecNarrativeUnusualItemReview",
    "index_sec_narrative_unusual_item_leads",
]
