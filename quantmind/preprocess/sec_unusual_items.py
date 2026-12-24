"""Source-preserving leads for analyst review of unusual SEC income items.

Exact US-GAAP concept matches identify topics worth reviewing; they do not
establish that an item is non-recurring, non-cash, or removable from earnings.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

from quantmind.preprocess.sec_edgar import SecFact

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


@dataclass(frozen=True, slots=True)
class SecUnusualItemLead:
    """One exact-tag observation that merits recurrence and accounting review."""

    category: SecUnusualItemCategory
    fact: SecFact
    review_questions: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class SecUnusualItemReview:
    """Unusual-item leads with explicit limits on coverage and interpretation."""

    leads: tuple[SecUnusualItemLead, ...]
    warnings: tuple[str, ...]


def index_sec_unusual_item_leads(
    facts: tuple[SecFact, ...],
) -> SecUnusualItemReview:
    """Find exact standard-tag leads without labelling earnings as normalized.

    The index deliberately ignores labels and custom taxonomy names. Every
    matching observation is retained, including multiple accessions and
    conflicting values. It does not decide recurrence, cash/non-cash status,
    materiality, tax effect, or whether an adjustment belongs in owner earnings.
    """
    leads: list[SecUnusualItemLead] = []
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
    leads.sort(
        key=lambda item: (
            item.fact.cik,
            item.fact.end,
            item.fact.start or item.fact.end,
            item.fact.accession_number or "",
            item.fact.tag,
            item.fact.value,
        )
    )
    warnings = [
        "A matched concept is a review lead, not a finding that the item is non-recurring or should be excluded from earnings."
    ]
    if not leads:
        warnings.append(
            "No exact-tag unusual-item leads were found in the supplied Company Facts observations. This is not evidence that unusual items were absent; custom tags, dimensional facts, filing text, or out-of-scope periods may contain relevant disclosures."
        )
    else:
        warnings.append(
            "Only the listed standard US-GAAP tags are screened. Custom taxonomy concepts and narrative-only disclosures are not classified."
        )
    return SecUnusualItemReview(leads=tuple(leads), warnings=tuple(warnings))


__all__ = [
    "SecUnusualItemCategory",
    "SecUnusualItemLead",
    "SecUnusualItemReview",
    "index_sec_unusual_item_leads",
]
