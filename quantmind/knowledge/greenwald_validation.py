"""Aggregate auditable Greenwald criterion evidence without scoring a business.

This layer joins source-readiness diagnostics to explicit valuation artifacts.
It is deliberately conservative: quantitative calculations are not proof of
competitive advantage, sustainable earnings, or a criterion being satisfied.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal, Protocol

from quantmind.knowledge.greenwald import GreenwaldAccountingNormalization
from quantmind.knowledge.greenwald_asset_valuation import (
    GreenwaldAssetValueBridge,
)
from quantmind.knowledge.greenwald_evidence_comparison import (
    GreenwaldEvidenceComparison,
)
from quantmind.knowledge.greenwald_valuation import GreenwaldEarningsPowerBridge

GreenwaldCriterion = Literal[
    "asset_value",
    "liabilities_and_claims",
    "earnings_power",
    "maintenance_and_reinvestment",
    "franchise_quality",
    "management_and_governance",
    "growth",
]


class _CriterionReadiness(Protocol):
    criterion: GreenwaldCriterion
    status: str
    evidence_count: int
    limitations: tuple[str, ...]


class _ReadinessReport(Protocol):
    issuer_name: str
    criteria: tuple[_CriterionReadiness, ...]


GreenwaldValidationStatus = Literal[
    "partially_supported",
    "insufficient_evidence",
    "conflicted",
    "not_assessed",
]


@dataclass(frozen=True, slots=True)
class GreenwaldCriterionValidation:
    """One criterion's evidence, calculation lineage and unresolved issues."""

    criterion: GreenwaldCriterion
    status: GreenwaldValidationStatus
    readiness_status: str
    evidence_ids: tuple[str, ...]
    assumption_names: tuple[str, ...]
    unresolved_comparison_ids: tuple[str, ...]
    quantitative_artifacts: tuple[str, ...]
    external_research_required: bool
    limitations: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class GreenwaldValidationReport:
    """Company-level criterion validation roll-up, not an investment rating."""

    company: str
    criteria: tuple[GreenwaldCriterionValidation, ...]

    def by_criterion(
        self, criterion: GreenwaldCriterion
    ) -> GreenwaldCriterionValidation:
        """Return the exact criterion entry."""
        return next(
            item for item in self.criteria if item.criterion == criterion
        )


def build_greenwald_validation_report(
    readiness: _ReadinessReport,
    *,
    normalization: GreenwaldAccountingNormalization | None = None,
    asset_value: GreenwaldAssetValueBridge | None = None,
    earnings_power: GreenwaldEarningsPowerBridge | None = None,
    comparisons: list[GreenwaldEvidenceComparison] | None = None,
) -> GreenwaldValidationReport:
    """Join readiness and valuation artifacts while preserving uncertainty.

    All supplied artifacts must identify the same company. Only evidence IDs
    actually present in attached artifacts are included. A same-period source
    conflict or non-comparable observation makes the affected criterion
    conflicted; period changes and consistent comparisons do not. This
    function never converts absent inputs to numeric zero or marks a criterion
    as satisfied merely because a calculation is available.
    """
    criteria = tuple(item.criterion for item in readiness.criteria)
    if len(criteria) != len(set(criteria)):
        raise ValueError(
            "readiness report contains duplicate Greenwald criteria"
        )
    company = readiness.issuer_name
    artifacts = [
        item for item in (normalization, asset_value, earnings_power) if item
    ]
    for artifact in artifacts:
        artifact_company = (
            artifact.valuation.company
            if isinstance(
                artifact,
                (GreenwaldAssetValueBridge, GreenwaldEarningsPowerBridge),
            )
            else artifact.company
        )
        if artifact_company.casefold() != company.casefold():
            raise ValueError(
                f"artifact company {artifact_company!r} does not match "
                f"readiness company {company!r}"
            )

    comparison_items = comparisons or []
    conflict_ids = {
        item.comparison_id
        for item in comparison_items
        if item.status in {"conflict", "not_comparable"}
    }
    asset_evidence = tuple(asset_value.evidence_ids) if asset_value else ()
    earnings_evidence = (
        tuple(earnings_power.evidence_ids) if earnings_power else ()
    )
    normalization_evidence = (
        tuple(item.evidence_id for item in normalization.evidence)
        if normalization
        else ()
    )
    evidence_by_criterion: dict[GreenwaldCriterion, tuple[str, ...]] = {
        "asset_value": tuple(dict.fromkeys(asset_evidence)),
        "liabilities_and_claims": tuple(
            dict.fromkeys(
                (tuple(asset_value.evidence_ids) if asset_value else ())
                + (tuple(normalization_evidence) if normalization else ())
            )
        ),
        "earnings_power": tuple(
            dict.fromkeys(earnings_evidence + normalization_evidence)
        ),
        "maintenance_and_reinvestment": tuple(
            dict.fromkeys(earnings_evidence + normalization_evidence)
        ),
        "franchise_quality": (),
        "management_and_governance": (),
        "growth": (),
    }
    assumptions_by_criterion: dict[GreenwaldCriterion, tuple[str, ...]] = {
        "asset_value": tuple(asset_value.assumption_names)
        if asset_value
        else (),
        "liabilities_and_claims": (
            tuple(asset_value.assumption_names) if asset_value else ()
        ),
        "earnings_power": (
            tuple(earnings_power.assumption_names) if earnings_power else ()
        ),
        "maintenance_and_reinvestment": (
            tuple(earnings_power.assumption_names) if earnings_power else ()
        ),
        "franchise_quality": (),
        "management_and_governance": (),
        "growth": (),
    }
    artifacts_by_criterion: dict[GreenwaldCriterion, tuple[str, ...]] = {
        "asset_value": ("asset_value_bridge",) if asset_value else (),
        "liabilities_and_claims": (
            ("asset_value_bridge",) if asset_value else ()
        ),
        "earnings_power": tuple(
            (["accounting_normalization"] if normalization else [])
            + (["earnings_power_bridge"] if earnings_power else [])
        ),
        "maintenance_and_reinvestment": ("earnings_power_bridge",)
        if earnings_power
        else (),
        "franchise_quality": (),
        "management_and_governance": (),
        "growth": (),
    }

    results: list[GreenwaldCriterionValidation] = []
    for item in readiness.criteria:
        criterion = item.criterion
        evidence_ids = evidence_by_criterion[criterion]
        assumptions = assumptions_by_criterion[criterion]
        quantitative_artifacts = artifacts_by_criterion[criterion]
        if criterion in {"asset_value", "liabilities_and_claims"}:
            artifact_comparison_ids = (
                asset_value.unresolved_comparison_ids if asset_value else []
            )
        elif criterion in {
            "earnings_power",
            "maintenance_and_reinvestment",
        }:
            artifact_comparison_ids = (
                normalization.unresolved_comparison_ids if normalization else []
            ) + (
                earnings_power.unresolved_comparison_ids
                if earnings_power
                else []
            )
        else:
            artifact_comparison_ids = []
        relevant_comparisons = tuple(
            sorted(conflict_ids & set(artifact_comparison_ids))
        )
        has_readiness = item.evidence_count > 0
        if relevant_comparisons:
            status: GreenwaldValidationStatus = "conflicted"
        elif not has_readiness and not evidence_ids:
            status = "not_assessed"
        elif item.status != "evidence_available" or not item.evidence_count:
            status = "insufficient_evidence"
        else:
            status = "partially_supported"

        limitations = list(item.limitations)
        if quantitative_artifacts:
            limitations.append(
                "Valuation calculations are traceable inputs, not proof that "
                "the Greenwald criterion is satisfied."
            )
        if criterion in {
            "franchise_quality",
            "management_and_governance",
            "growth",
            "maintenance_and_reinvestment",
        }:
            limitations.append(
                "SEC disclosures alone do not establish the qualitative "
                "or through-cycle conclusion; corroborating research is required."
            )
        if relevant_comparisons:
            limitations.append(
                "Unresolved source conflicts or non-comparable observations "
                "must be reviewed before relying on affected figures."
            )
        results.append(
            GreenwaldCriterionValidation(
                criterion=criterion,
                status=status,
                readiness_status=item.status,
                evidence_ids=evidence_ids,
                assumption_names=assumptions,
                unresolved_comparison_ids=relevant_comparisons,
                quantitative_artifacts=quantitative_artifacts,
                external_research_required=criterion
                in {
                    "asset_value",
                    "liabilities_and_claims",
                    "earnings_power",
                    "maintenance_and_reinvestment",
                    "franchise_quality",
                    "management_and_governance",
                    "growth",
                },
                limitations=tuple(dict.fromkeys(limitations)),
            )
        )
    return GreenwaldValidationReport(company=company, criteria=tuple(results))
