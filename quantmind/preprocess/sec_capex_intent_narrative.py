"""Discovery-only capex intent phrases from SEC filing narratives.

Phrase matches are source locators for analyst review. They do not determine
maintenance capex, growth capex, economic useful life, or owner earnings.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from quantmind.preprocess.sec_filing_narratives import SecFilingNarrativeSection

_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(r"\\bmaintenance capital expenditures?\\b", re.IGNORECASE),
    re.compile(r"\\bsustaining capital expenditures?\\b", re.IGNORECASE),
    re.compile(r"\\bmaintenance capex\\b", re.IGNORECASE),
    re.compile(r"\\bgrowth capex\\b", re.IGNORECASE),
    re.compile(r"\\bexpansion capital expenditures?\\b", re.IGNORECASE),
    re.compile(r"\\breplacement capital expenditures?\\b", re.IGNORECASE),
    re.compile(
        r"\\bcapital expenditures? for (?:capacity )?expansion\\b",
        re.IGNORECASE,
    ),
    re.compile(
        r"\\bcapital expenditures? to (?:maintain|sustain|expand|increase) capacity\\b",
        re.IGNORECASE,
    ),
)


@dataclass(frozen=True, slots=True)
class SecCapexIntentNarrativeLead:
    """One exact narrative phrase and its source section."""

    section: SecFilingNarrativeSection
    matched_terms: tuple[str, ...]
    excerpt: str
    excerpt_line_start: int
    excerpt_line_end: int
    warning: str


@dataclass(frozen=True, slots=True)
class SecCapexIntentNarrativeReview:
    """Narrative capex-intent leads and explicit coverage limitations."""

    leads: tuple[SecCapexIntentNarrativeLead, ...]
    section_count: int
    warnings: tuple[str, ...]


def index_sec_capex_intent_narrative_leads(
    sections: tuple[SecFilingNarrativeSection, ...],
) -> SecCapexIntentNarrativeReview:
    """Find explicit capex-intent phrases without classifying expenditures.

    One lead is emitted per section. The first match anchors a bounded excerpt;
    all exact matched phrases are retained. The complete original section
    remains attached for accession, source and context review.
    """
    leads: list[SecCapexIntentNarrativeLead] = []
    warnings = [
        "Narrative capex-intent phrases are discovery leads only; they do not establish which expenditures are maintenance, growth, economically necessary, or appropriate owner-earnings deductions."
    ]
    for section in sections:
        matches = tuple(
            match
            for pattern in _PATTERNS
            for match in pattern.finditer(section.text)
        )
        if not matches:
            continue
        first = min(matches, key=lambda match: match.start())
        start = max(0, first.start() - 180)
        end = min(len(section.text), first.end() + 180)
        excerpt = section.text[start:end]
        line_start = section.line_start + section.text[:start].count("\\n")
        line_end = line_start + excerpt.count("\\n")
        terms = tuple(
            dict.fromkeys(
                match.group(0)
                for match in sorted(matches, key=lambda item: item.start())
            )
        )
        leads.append(
            SecCapexIntentNarrativeLead(
                section=section,
                matched_terms=terms,
                excerpt=excerpt,
                excerpt_line_start=line_start,
                excerpt_line_end=line_end,
                warning=(
                    "Review the full filing, cash-flow statement, PP&E and "
                    "intangible asset roll-forwards, capacity changes, "
                    "acquisitions, disposals and management context. Labels "
                    "may be promotional, forward-looking, incomplete or "
                    "inconsistent with actual cash expenditure."
                ),
            )
        )
    leads.sort(
        key=lambda item: (
            item.section.issuer_cik,
            item.section.filing_date,
            item.section.accession_number,
            item.section.section_order,
        )
    )
    if not sections:
        warnings.append(
            "No narrative sections were supplied; capex-intent coverage is unknown, not evidence that no maintenance or growth disclosures exist."
        )
    if not leads:
        warnings.append(
            "No explicit capex-intent phrases were found in supplied narrative sections; disclosures may use other wording or appear only in tables."
        )
    return SecCapexIntentNarrativeReview(
        leads=tuple(leads),
        section_count=len(sections),
        warnings=tuple(dict.fromkeys(warnings)),
    )


__all__ = [
    "SecCapexIntentNarrativeLead",
    "SecCapexIntentNarrativeReview",
    "index_sec_capex_intent_narrative_leads",
]
