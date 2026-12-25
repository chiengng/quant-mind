"""Assemble reviewed SEC research and valuation artifacts into a Greenwald case.
"""

from __future__ import annotations

from datetime import date, datetime
from typing import Literal, Protocol

from quantmind.flows.sec_greenwald_research import SecGreenwaldSourceScope
from quantmind.knowledge.greenwald import (
    GreenwaldAccountingNormalization,
    GreenwaldAnalystAssumption,
    GreenwaldEvidenceReference,
    GreenwaldExternalRequirement,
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
from quantmind.knowledge.greenwald_research_case import (
    GreenwaldCaseArtifactReference,
    GreenwaldCaseIssue,
    GreenwaldCaseMarketObservation,
    GreenwaldCaseSourceFamily,
    GreenwaldResearchCase,
)
from quantmind.knowledge.greenwald_scenarios import (
    GreenwaldValuationScenarioResult,
)
from quantmind.knowledge.greenwald_validation import (
    build_greenwald_validation_report,
)
from quantmind.knowledge.greenwald_valuation import GreenwaldEarningsPowerBridge
from quantmind.preprocess.sec_edgar import SecIssuer
from quantmind.preprocess.sec_greenwald_readiness import (
    SecGreenwaldReadinessReport,
)


class GreenwaldCaseResearchBundle(Protocol):
    """Minimum SEC bundle contract consumed by case assembly."""

    issuer: SecIssuer
    readiness: SecGreenwaldReadinessReport
    source_scopes: tuple[SecGreenwaldSourceScope, ...]
    warnings: tuple[str, ...]


def assemble_greenwald_research_case(
    bundle: GreenwaldCaseResearchBundle,
    *,
    case_id: str,
    created_at: datetime,
    valuation_date: date,
    information_cutoff: date,
    reporting_period: str,
    period_type: Literal[
        "fiscal_year", "quarter", "interim", "ltm", "calendar_year", "other"
    ],
    currency: str,
    monetary_unit: str,
    share_unit: str,
    source_snapshot_sha256: str,
    source_manifest_sha256: str,
    source_family_states: tuple[GreenwaldCaseSourceFamily, ...],
    evidence: tuple[GreenwaldEvidenceReference, ...] = (),
    assumptions: tuple[GreenwaldAnalystAssumption, ...] = (),
    external_requirements: tuple[GreenwaldExternalRequirement, ...] = (),
    artifacts: tuple[GreenwaldCaseArtifactReference, ...] = (),
    unresolved_items: tuple[GreenwaldCaseIssue, ...] = (),
    market_observations: tuple[GreenwaldCaseMarketObservation, ...] = (),
    normalization: GreenwaldAccountingNormalization | None = None,
    asset_value: GreenwaldAssetValueBridge | None = None,
    earnings_power: GreenwaldEarningsPowerBridge | None = None,
    franchise_value: GreenwaldFranchiseValueAnalysis | None = None,
    scenarios: list[GreenwaldValuationScenarioResult] | None = None,
    margin_of_safety: GreenwaldMarginOfSafetyAnalysis | None = None,
    comparisons: list[GreenwaldEvidenceComparison] | None = None,
    additional_warnings: tuple[str, ...] = (),
) -> GreenwaldResearchCase:
    """Validate supplied artifacts and assemble a provenance-preserving case.

    Source-family collection states are explicit caller inputs. The SEC
    source-scope record count is checked against collected/partial states, but
    a zero scope count is never used to infer whether a source was uncollected,
    unavailable, not applicable or successfully collected with zero records.
    """
    scope_names = [scope.source_family for scope in bundle.source_scopes]
    state_names = [state.source_family for state in source_family_states]
    if len(scope_names) != len(set(scope_names)):
        raise ValueError("SEC bundle contains duplicate source-family scopes")
    if len(state_names) != len(set(state_names)):
        raise ValueError("source_family_states must be unique")
    if set(scope_names) != set(state_names):
        raise ValueError(
            "source_family_states must cover exactly the "
            "SEC bundle source scopes"
        )

    states_by_name = {
        state.source_family: state for state in source_family_states
    }
    source_families: list[GreenwaldCaseSourceFamily] = []
    for scope in bundle.source_scopes:
        state = states_by_name[scope.source_family]
        if state.status in {"collected", "partial"}:
            if state.records_collected != scope.records_collected:
                raise ValueError(
                    f"source-family count for {scope.source_family!r} "
                    "does not match the SEC bundle scope"
                )
        elif scope.records_collected != 0:
            raise ValueError(
                f"source-family status for {scope.source_family!r} conflicts "
                "with records reported by the SEC bundle"
            )
        source_families.append(
            state.model_copy(
                update={
                    "forms": scope.forms,
                    "start_date": scope.start_date,
                    "end_date": scope.end_date,
                    "record_limit": scope.record_limit,
                    "source_urls": scope.source_urls,
                    "auto_discovered": scope.auto_discovered,
                }
            )
        )

    validation_report = build_greenwald_validation_report(
        bundle.readiness,
        normalization=normalization,
        asset_value=asset_value,
        earnings_power=earnings_power,
        franchise_value=franchise_value,
        scenarios=scenarios,
        margin_of_safety=margin_of_safety,
        comparisons=comparisons,
    )
    warnings = (
        *bundle.warnings,
        *bundle.readiness.warnings,
        *additional_warnings,
    )
    return GreenwaldResearchCase(
        case_id=case_id,
        created_at=created_at,
        issuer_cik=bundle.issuer.cik,
        issuer_name=bundle.issuer.name,
        information_cutoff=information_cutoff,
        valuation_date=valuation_date,
        reporting_period=reporting_period,
        period_type=period_type,
        currency=currency,
        monetary_unit=monetary_unit,
        share_unit=share_unit,
        source_snapshot_sha256=source_snapshot_sha256,
        source_manifest_sha256=source_manifest_sha256,
        source_families=tuple(source_families),
        evidence=evidence,
        assumptions=assumptions,
        external_requirements=external_requirements,
        artifacts=artifacts,
        validation_report=validation_report,
        unresolved_items=unresolved_items,
        market_observations=market_observations,
        warnings=warnings,
    )
