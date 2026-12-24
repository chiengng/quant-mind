"""Discovery of SEC tables relevant to Greenwald asset and claims review.

The index preserves original filing tables and emits only keyword-based review
leads. It does not interpret balances, estimate fair values or decide claim
priority.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Literal

from quantmind.preprocess.sec_filing_tables import (
    SecFilingFootnoteEvidence,
    SecFilingTableEvidence,
    SecFilingTableIndex,
)

SecGreenwaldAssetClaimDimension = Literal[
    "receivables_quality",
    "inventory_quality",
    "property_plant_equipment",
    "asset_reproduction_cost",
    "goodwill_and_intangibles",
    "lease_commitments",
    "debt_maturities",
    "pension_obligations",
    "commitments_and_contingencies",
    "tax_assets_and_liabilities",
    "noncontrolling_and_preferred_claims",
]


@dataclass(frozen=True, slots=True)
class SecGreenwaldAssetClaimTableCandidate:
    """One source-preserving table offered for asset or claim review."""

    table: SecFilingTableEvidence
    dimensions: tuple[SecGreenwaldAssetClaimDimension, ...]
    matched_signals: tuple[str, ...]
    warnings: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class SecGreenwaldAssetClaimTableReview:
    """Asset/claims table leads and coverage diagnostics."""

    candidates: tuple[SecGreenwaldAssetClaimTableCandidate, ...]
    table_count: int
    warnings: tuple[str, ...]
    footnotes: tuple[SecFilingFootnoteEvidence, ...] = ()


_PATTERNS: tuple[
    tuple[SecGreenwaldAssetClaimDimension, re.Pattern[str]],
    ...,
] = (
    (
        "receivables_quality",
        re.compile(
            r"allowance for credit losses|allowance for doubtful accounts|"
            r"accounts receivable aging|bad debt expense",
            re.I,
        ),
    ),
    (
        "inventory_quality",
        re.compile(
            r"inventory (?:by|components|write.?down|obsolescence)|"
            r"raw materials|finished goods",
            re.I,
        ),
    ),
    (
        "property_plant_equipment",
        re.compile(
            r"property[, ]+plant[, ]+and[, ]+equipment|\bPP&E\b|"
            r"accumulated depreciation|capital expenditures",
            re.I,
        ),
    ),
    (
        "asset_reproduction_cost",
        re.compile(
            r"replacement cost|current replacement value|reproduction cost|"
            r"cost to replace|replacement value|rebuild cost|"
            r"reconstruction cost",
            re.I,
        ),
    ),
    (
        "goodwill_and_intangibles",
        re.compile(
            r"goodwill|intangible assets|impairment charge|impairment testing",
            re.I,
        ),
    ),
    (
        "lease_commitments",
        re.compile(
            r"operating lease|finance lease|lease liabilities|lease maturity",
            re.I,
        ),
    ),
    (
        "debt_maturities",
        re.compile(
            r"debt maturit|long.?term debt|borrowings|notes payable",
            re.I,
        ),
    ),
    (
        "pension_obligations",
        re.compile(
            r"defined benefit|pension obligation|postretirement benefit",
            re.I,
        ),
    ),
    (
        "commitments_and_contingencies",
        re.compile(
            r"commitments and contingencies|purchase obligations|"
            r"legal proceedings|loss contingenc",
            re.I,
        ),
    ),
    (
        "tax_assets_and_liabilities",
        re.compile(
            r"deferred tax assets|deferred tax liabilities|"
            r"uncertain tax position|valuation allowance",
            re.I,
        ),
    ),
    (
        "noncontrolling_and_preferred_claims",
        re.compile(
            r"noncontrolling interest|noncontrolling interests|preferred stock",
            re.I,
        ),
    ),
)


def _table_text(table: SecFilingTableEvidence) -> str:
    parts = [table.caption or "", table.summary or ""]
    for row in table.rows:
        parts.extend(cell.text for cell in row.cells)
    return " ".join(parts)


def discover_sec_greenwald_asset_claim_tables(
    table_index: SecFilingTableIndex,
) -> SecGreenwaldAssetClaimTableReview:
    """Find asset-quality, liability and claim tables for manual review."""
    candidates: list[SecGreenwaldAssetClaimTableCandidate] = []
    warnings = list(table_index.warnings)

    for table in table_index.tables:
        text = _table_text(table)
        dimensions: tuple[SecGreenwaldAssetClaimDimension, ...] = tuple(
            dimension
            for dimension, pattern in _PATTERNS
            if pattern.search(text)
        )
        if not dimensions:
            continue
        local_warnings = [
            "Keyword matches are review leads only; they do not establish "
            "asset quality, fair value, liability completeness or claim priority."
        ]
        if table.truncated:
            local_warnings.append(
                "The source table was truncated by extraction bounds; inspect "
                "the original filing before drawing conclusions."
            )
        candidates.append(
            SecGreenwaldAssetClaimTableCandidate(
                table=table,
                dimensions=dimensions,
                matched_signals=dimensions,
                warnings=tuple(local_warnings),
            )
        )

    if not table_index.tables:
        warnings.append(
            "No filing tables were supplied; asset and claims table coverage "
            "is unknown, not evidence that disclosures are absent."
        )
    elif not candidates:
        warnings.append(
            "No table matched the asset/claims discovery terms; coverage "
            "remains unknown, not evidence of absence."
        )
    return SecGreenwaldAssetClaimTableReview(
        candidates=tuple(candidates),
        table_count=len(table_index.tables),
        warnings=tuple(dict.fromkeys(warnings)),
        footnotes=tuple(
            footnote
            for footnote in table_index.footnotes
            if footnote.accession_number
            in {candidate.table.accession_number for candidate in candidates}
        ),
    )


__all__ = [
    "SecGreenwaldAssetClaimDimension",
    "SecGreenwaldAssetClaimTableCandidate",
    "SecGreenwaldAssetClaimTableReview",
    "discover_sec_greenwald_asset_claim_tables",
]
