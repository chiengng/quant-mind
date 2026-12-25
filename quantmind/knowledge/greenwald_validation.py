"""Aggregate auditable Greenwald criterion evidence without scoring a business.

This layer joins source-readiness diagnostics to explicit valuation artifacts.
It is deliberately conservative: quantitative calculations are not proof of
competitive advantage, sustainable earnings, or a criterion being satisfied.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from decimal import Decimal
from typing import Literal, Protocol

from quantmind.knowledge.greenwald import (
    GreenwaldAccountingNormalization,
    _share_count_unit,
)
from quantmind.knowledge.greenwald_asset_valuation import (
    GreenwaldAssetValueBridge,
)
from quantmind.knowledge.greenwald_evidence_comparison import (
    GreenwaldEvidenceComparison,
)
from quantmind.knowledge.greenwald_franchise_value import (
    GreenwaldFranchiseValueAnalysis,
)
from quantmind.knowledge.greenwald_margin_of_safety import (
    GreenwaldMarginOfSafetyAnalysis,
)
from quantmind.knowledge.greenwald_scenarios import (
    GreenwaldValuationScenarioResult,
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
    @property
    def criterion(self) -> GreenwaldCriterion: ...

    @property
    def status(self) -> str: ...

    @property
    def evidence_count(self) -> int: ...

    @property
    def limitations(self) -> tuple[str, ...]: ...


class _ReadinessReport(Protocol):
    @property
    def issuer_cik(self) -> str: ...

    @property
    def issuer_name(self) -> str: ...

    @property
    def criteria(self) -> Sequence[_CriterionReadiness]: ...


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
    franchise_value: GreenwaldFranchiseValueAnalysis | None = None,
    scenarios: list[GreenwaldValuationScenarioResult] | None = None,
    margin_of_safety: GreenwaldMarginOfSafetyAnalysis | None = None,
    comparisons: list[GreenwaldEvidenceComparison] | None = None,
) -> GreenwaldValidationReport:
    """Join readiness and valuation artifacts while preserving uncertainty.

    All supplied artifacts must identify the same company, information
    cutoff, reporting period, monetary unit, diluted-share count and share
    scale where those dimensions are present. Only evidence IDs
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
    if not readiness.issuer_cik.strip():
        raise ValueError("readiness issuer CIK must not be blank")
    if not company.strip():
        raise ValueError("readiness issuer name must not be blank")
    artifacts = [
        item
        for item in (normalization, asset_value, earnings_power)
        if item is not None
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

    if normalization is not None and earnings_power is not None:
        attached_metrics = [
            metric
            for metric in normalization.metrics
            if (
                metric.name,
                metric.period,
                metric.unit,
            )
            == (
                earnings_power.metric_name,
                earnings_power.period,
                earnings_power.unit,
            )
        ]
        if len(attached_metrics) != 1:
            raise ValueError(
                "earnings power metric must match exactly one metric "
                "attached to the supplied normalization"
            )
        if (
            earnings_power.normalized_metric is not None
            and attached_metrics[0] != earnings_power.normalized_metric
        ):
            raise ValueError(
                "earnings power normalized metric must match a metric "
                "attached to the supplied normalization"
            )

    scenario_items = scenarios or []
    all_cutoffs = [
        normalization.as_of if normalization else None,
        asset_value.valuation.as_of if asset_value else None,
        earnings_power.valuation.as_of if earnings_power else None,
        franchise_value.as_of if franchise_value else None,
        *(scenario.as_of for scenario in scenario_items),
        margin_of_safety.as_of if margin_of_safety else None,
    ]
    all_cutoffs = [value for value in all_cutoffs if value is not None]
    if all_cutoffs and any(
        value != all_cutoffs[0] for value in all_cutoffs[1:]
    ):
        raise ValueError(
            "valuation artifacts must share one information cutoff"
        )

    if franchise_value is not None:
        if franchise_value.company.casefold() != company.casefold():
            raise ValueError(
                "franchise analysis company does not match readiness"
            )
    for scenario in scenario_items:
        if scenario.company.casefold() != company.casefold():
            raise ValueError("scenario company does not match readiness")
    if margin_of_safety is not None:
        if margin_of_safety.company.casefold() != company.casefold():
            raise ValueError(
                "margin-of-safety company does not match readiness"
            )

    valuation_periods = [
        asset_value.period if asset_value else None,
        earnings_power.period if earnings_power else None,
        franchise_value.period if franchise_value else None,
        *(scenario.period for scenario in scenario_items),
    ]
    valuation_periods = [
        value for value in valuation_periods if value is not None
    ]
    if valuation_periods and any(
        value.strip().casefold() != valuation_periods[0].strip().casefold()
        for value in valuation_periods[1:]
    ):
        raise ValueError("valuation artifacts must share one reporting period")

    share_counts = [
        asset_value.valuation.diluted_shares if asset_value else None,
        earnings_power.valuation.diluted_shares if earnings_power else None,
        franchise_value.diluted_shares if franchise_value else None,
        *(scenario.diluted_shares for scenario in scenario_items),
    ]
    share_counts = [value for value in share_counts if value is not None]
    if share_counts and any(
        value != share_counts[0] for value in share_counts[1:]
    ):
        raise ValueError("valuation artifacts must share diluted share counts")

    preferred_claims = [
        asset_value.valuation.preferred_claims if asset_value else None,
        franchise_value.preferred_claims if franchise_value else None,
        *(scenario.preferred_claims for scenario in scenario_items),
    ]
    preferred_claims = [
        value for value in preferred_claims if value is not None
    ]
    if preferred_claims and any(
        value != preferred_claims[0] for value in preferred_claims[1:]
    ):
        raise ValueError("valuation artifacts must share preferred claims")

    if asset_value is not None and franchise_value is not None:
        if (
            asset_value.valuation.net_asset_value
            != franchise_value.reproduction_net_asset_value
        ):
            raise ValueError(
                "franchise analysis NAV must match the asset valuation NAV"
            )
    if asset_value is not None:
        for scenario in scenario_items:
            nav_adjustment = Decimal(
                scenario.assumption_bindings[
                    "reproduction_nav_adjustment"
                ].value
            )
            if (
                scenario.reproduction_net_asset_value
                != asset_value.valuation.net_asset_value + nav_adjustment
            ):
                raise ValueError(
                    "scenario NAV must match asset valuation NAV plus "
                    "the explicit NAV adjustment"
                )

    share_units = [
        asset_value.diluted_shares_unit if asset_value else None,
        franchise_value.diluted_shares_unit if franchise_value else None,
        _share_count_unit(earnings_power.unit) if earnings_power else None,
        *(_share_count_unit(scenario.unit) for scenario in scenario_items),
    ]
    share_units = [value for value in share_units if value is not None]
    if share_units and any(
        value.strip().casefold() != share_units[0].strip().casefold()
        for value in share_units[1:]
    ):
        raise ValueError("valuation artifacts must share diluted share units")

    valuation_units = [
        asset_value.unit if asset_value else None,
        earnings_power.unit if earnings_power else None,
        franchise_value.unit if franchise_value else None,
        *(scenario.unit for scenario in scenario_items),
    ]
    valuation_units = [value for value in valuation_units if value is not None]
    if valuation_units and any(
        value.strip().casefold() != valuation_units[0].strip().casefold()
        for value in valuation_units[1:]
    ):
        raise ValueError("valuation artifacts must share one unit")
    if margin_of_safety is not None and valuation_units:
        valuation_currency = valuation_units[0].split(maxsplit=1)[0]
        if (
            margin_of_safety.currency.casefold()
            != valuation_currency.casefold()
        ):
            raise ValueError("market-price currency must match valuation unit")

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
        "franchise_quality": tuple(
            dict.fromkeys(
                (tuple(franchise_value.evidence_ids) if franchise_value else ())
                + tuple(
                    evidence_id
                    for scenario in scenario_items
                    for evidence_id in scenario.evidence_ids
                )
                + (
                    (
                        tuple(margin_of_safety.valuation_evidence_ids)
                        + (margin_of_safety.market_price_evidence_id,)
                    )
                    if margin_of_safety
                    else ()
                )
            )
        ),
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
        "franchise_quality": tuple(
            dict.fromkeys(
                (
                    tuple(franchise_value.assumption_names)
                    if franchise_value
                    else ()
                )
                + tuple(
                    assumption_name
                    for scenario in scenario_items
                    for assumption_name in scenario.assumption_names
                )
                + (
                    tuple(margin_of_safety.assumption_names)
                    if margin_of_safety
                    else ()
                )
            )
        ),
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
        "franchise_quality": tuple(
            (["franchise_value_analysis"] if franchise_value else [])
            + (["valuation_scenario_results"] if scenario_items else [])
            + (["margin_of_safety_analysis"] if margin_of_safety else [])
        ),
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
        elif criterion == "franchise_quality":
            artifact_comparison_ids = (
                franchise_value.unresolved_comparison_ids
                if franchise_value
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
