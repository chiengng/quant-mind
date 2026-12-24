"""Source-preserving leads for analyst review of unusual SEC income items.

Exact US-GAAP concept matches identify topics worth reviewing; taxonomy-label
matches for issuer-specific concepts are weaker discovery leads only. Neither
establishes that an item is non-recurring, non-cash, or removable from earnings.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Literal, Mapping

from quantmind.preprocess.sec_edgar import SecFact
from quantmind.preprocess.sec_taxonomy import TaxonomyData

SecUnusualItemCategory = Literal[
    "impairment",
    "restructuring",
    "litigation_or_settlement",
    "asset_disposal",
    "debt_extinguishment",
    "acquisition_cost",
    "discontinued_operations",
]

_TAG_CATEGORIES: dict[str, SecUnusualItemCategory] = {
    "GoodwillImpairmentLoss": "impairment",
    "AssetImpairmentCharges": "impairment",
    "RestructuringCharges": "restructuring",
    "LitigationSettlementExpense": "litigation_or_settlement",
    "GainLossOnSaleOfPropertyPlantAndEquipment": "asset_disposal",
    "GainLossOnExtinguishmentOfDebt": "debt_extinguishment",
    "BusinessCombinationAcquisitionRelatedCosts": "acquisition_cost",
    "IncomeLossFromDiscontinuedOperationsNetOfTax": "discontinued_operations",
}

_LABEL_PATTERNS: tuple[tuple[SecUnusualItemCategory, re.Pattern[str]], ...] = (
    ("impairment", re.compile(r"\bimpairment\b", re.IGNORECASE)),
    ("restructuring", re.compile(r"\brestructur(?:e|ing|ed)\b", re.IGNORECASE)),
    (
        "litigation_or_settlement",
        re.compile(
            r"\b(litigation|legal settlement|settlement expense)\b",
            re.IGNORECASE,
        ),
    ),
    (
        "asset_disposal",
        re.compile(
            r"\b(gain|loss) on (sale|disposal)\b|\basset disposal\b",
            re.IGNORECASE,
        ),
    ),
    (
        "debt_extinguishment",
        re.compile(
            r"\b(extinguishment|early retirement) of debt\b", re.IGNORECASE
        ),
    ),
    (
        "acquisition_cost",
        re.compile(
            r"\b(acquisition|business combination) (related )?(cost|expense)s?\b",
            re.IGNORECASE,
        ),
    ),
    (
        "discontinued_operations",
        re.compile(r"\bdiscontinued operations?\b", re.IGNORECASE),
    ),
)


@dataclass(frozen=True, slots=True)
class SecUnusualItemLead:
    """One exact-tag or taxonomy-label observation for analyst review."""

    category: SecUnusualItemCategory
    fact: SecFact
    review_questions: tuple[str, ...]
    evidence_kind: Literal["standard_tag", "taxonomy_label_candidate"] = (
        "standard_tag"
    )
    taxonomy_concept_qname: str | None = None
    taxonomy_label: str | None = None
    taxonomy_source_url: str | None = None


@dataclass(frozen=True, slots=True)
class SecUnusualItemReview:
    """Unusual-item leads with explicit coverage and interpretation limits."""

    leads: tuple[SecUnusualItemLead, ...]
    warnings: tuple[str, ...]


def _taxonomy_label_category(
    label: str,
) -> SecUnusualItemCategory | None:
    for category, pattern in _LABEL_PATTERNS:
        if pattern.search(label):
            return category
    return None


def _custom_taxonomy_leads(
    facts: tuple[SecFact, ...],
    taxonomies_by_accession: Mapping[str, TaxonomyData],
    warnings: list[str],
) -> list[SecUnusualItemLead]:
    """Discover custom-tag leads only when accession taxonomy and label match."""
    leads: list[SecUnusualItemLead] = []
    for fact in facts:
        if fact.taxonomy == "us-gaap" or not fact.accession_number:
            continue
        taxonomy = taxonomies_by_accession.get(fact.accession_number)
        if taxonomy is None:
            continue
        concepts = tuple(
            concept for concept in taxonomy.concepts if concept.name == fact.tag
        )
        concept_qnames = {item.qname for item in concepts}
        if len(concept_qnames) > 1:
            warnings.append(
                f"{fact.taxonomy}:{fact.tag} in accession "
                f"{fact.accession_number} matches multiple taxonomy QNames; "
                "custom unusual-item discovery is ambiguous."
            )
            continue
        if not concept_qnames:
            continue
        qname = next(iter(concept_qnames))
        labels = tuple(
            label
            for label in taxonomy.labels
            if label.concept_qname == qname
            and label.language in {None, "en", "en-US"}
        )
        for label in labels:
            category = _taxonomy_label_category(label.text)
            if category is None:
                continue
            leads.append(
                SecUnusualItemLead(
                    category=category,
                    fact=fact,
                    review_questions=(
                        "Does the issuer-specific concept describe an unusual item or a normal operating cost?",
                        "Does the item recur across periods or appear under another taxonomy concept?",
                        "What are the cash-flow, tax, and non-controlling-interest effects?",
                        "Do the filing narrative and supporting notes reconcile to this fact?",
                    ),
                    evidence_kind="taxonomy_label_candidate",
                    taxonomy_concept_qname=qname,
                    taxonomy_label=label.text,
                    taxonomy_source_url=label.source_url,
                )
            )
    return leads


def index_sec_unusual_item_leads(
    facts: tuple[SecFact, ...],
    *,
    taxonomies_by_accession: Mapping[str, TaxonomyData] | None = None,
) -> SecUnusualItemReview:
    """Find standard-tag leads and weaker custom-label discovery candidates.

    Standard concepts are matched exactly. Custom concepts are considered only
    when the fact accession has a parsed taxonomy, the local concept name is
    unique in that taxonomy, and an English taxonomy label contains a narrowly
    defined unusual-item phrase. The label is discovery evidence, not proof of
    accounting meaning. Every source fact remains intact; recurrence,
    cash/non-cash status, materiality, tax effect and adjustment eligibility
    remain analyst decisions.
    """
    leads: list[SecUnusualItemLead] = []
    warnings: list[str] = []
    for fact in facts:
        if fact.taxonomy != "us-gaap":
            continue
        category = _TAG_CATEGORIES.get(fact.tag)
        if category is None:
            continue
        leads.append(
            SecUnusualItemLead(
                category=category,
                fact=fact,
                review_questions=(
                    "Is the item economically unusual or part of the issuer's normal operations?",
                    "Does it recur across prior periods or represent a recurring cost under another label?",
                    "What are the cash-flow, tax, and non-controlling-interest effects?",
                    "Do the filing narrative and supporting notes reconcile to this fact?",
                ),
            )
        )
    if taxonomies_by_accession:
        leads.extend(
            _custom_taxonomy_leads(facts, taxonomies_by_accession, warnings)
        )
    leads.sort(
        key=lambda item: (
            item.fact.cik,
            item.fact.end,
            item.fact.start or item.fact.end,
            item.fact.accession_number or "",
            item.fact.taxonomy,
            item.fact.tag,
            item.evidence_kind,
            item.taxonomy_concept_qname or "",
            item.taxonomy_label or "",
            item.fact.value,
        )
    )
    warnings.insert(
        0,
        "A matched concept or taxonomy label is a review lead, not a finding that the item is non-recurring or should be excluded from earnings.",
    )
    if not leads:
        warnings.append(
            "No exact-tag unusual-item leads or narrowly matched custom taxonomy labels were found in the supplied evidence. This is not evidence that unusual items were absent; narrative-only disclosures, unmapped concepts, or out-of-scope periods may contain relevant information."
        )
    if not any(item.evidence_kind == "standard_tag" for item in leads):
        warnings.append(
            "No exact standard US-GAAP unusual-item tags were found in the supplied Company Facts observations."
        )
    if not any(
        item.evidence_kind == "taxonomy_label_candidate" for item in leads
    ):
        warnings.append(
            "No custom taxonomy label candidates were identified. Custom labels may be unavailable, ambiguous, or use terminology outside the narrow discovery patterns."
        )
    else:
        warnings.append(
            "Custom taxonomy label matches are discovery-only candidates; labels may be broad or context-dependent and require filing-level analyst review."
        )
    return SecUnusualItemReview(
        leads=tuple(leads),
        warnings=tuple(dict.fromkeys(warnings)),
    )


__all__ = [
    "SecUnusualItemCategory",
    "SecUnusualItemLead",
    "SecUnusualItemReview",
    "index_sec_unusual_item_leads",
]
