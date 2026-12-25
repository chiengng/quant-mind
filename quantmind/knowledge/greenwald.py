"""Greenwald asset-value and earnings-power valuation contracts.

These are transparent calculation inputs, not automated appraisals. Every
adjusted asset value and every earnings adjustment must be supplied explicitly.
"""

import re
from datetime import datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from quantmind.knowledge._base import SourceRef
from quantmind.knowledge._flatten import FlattenKnowledge


def _require_finite(value: Decimal, field_name: str) -> None:
    """Reject non-finite numeric inputs before they enter calculations."""
    if not value.is_finite():
        raise ValueError(f"{field_name} must be finite")


def _share_count_unit(monetary_unit: str) -> str:
    """Return the share-count scale paired with a monetary unit."""
    normalized = monetary_unit.strip().casefold()
    for suffix, share_unit in (
        (" billions", "billion shares"),
        (" billion", "billion shares"),
        (" millions", "million shares"),
        (" million", "million shares"),
        (" thousands", "thousand shares"),
        (" thousand", "thousand shares"),
    ):
        if normalized.endswith(suffix):
            currency_code = normalized[: -len(suffix)].strip()
            if re.fullmatch(r"[a-z]{3}", currency_code):
                return share_unit
            break
    if re.fullmatch(r"[a-z]{3}", normalized):
        return "shares"
    raise ValueError(
        "monetary unit must be a three-letter currency code with an optional "
        "thousand, million or billion scale"
    )


class AssetValueLine(BaseModel):
    """One reported asset and its explicitly assumed value for the chosen basis."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    name: str = Field(min_length=1)
    reported_value: Decimal = Field(ge=0)
    adjusted_value: Decimal = Field(ge=0)
    adjustment_rationale: str | None = None

    @model_validator(mode="after")
    def require_rationale_for_adjustment(self) -> "AssetValueLine":
        """Require finite values and an explanation for every adjustment."""
        _require_finite(self.reported_value, "reported_value")
        _require_finite(self.adjusted_value, "adjusted_value")
        if self.adjusted_value != self.reported_value and not (
            self.adjustment_rationale and self.adjustment_rationale.strip()
        ):
            raise ValueError(
                "adjustment_rationale is required when values differ"
            )
        return self


class AssetValuation(FlattenKnowledge):
    """Asset-based valuation for one explicit reporting period and basis."""

    item_type: Literal["asset_valuation"] = "asset_valuation"

    company: str = Field(min_length=1)
    period: str = Field(min_length=1)
    valuation_basis: Literal["liquidation", "reproduction"]
    business_viability: Literal["viable", "non_viable", "uncertain"]
    unit: str = Field(min_length=1)
    diluted_shares_unit: str = Field(min_length=1)
    assets: list[AssetValueLine] = Field(min_length=1)
    total_liabilities: Decimal = Field(ge=0)
    preferred_claims: Decimal = Field(default=Decimal("0"), ge=0)
    diluted_shares: Decimal = Field(gt=0)

    @model_validator(mode="after")
    def validate_valuation_units(self) -> "AssetValuation":
        """Keep asset amounts and diluted shares on compatible scales."""
        if not self.company.strip():
            raise ValueError("asset valuation company must not be blank")
        if not self.period.strip():
            raise ValueError("asset valuation period must not be blank")
        if not self.unit.strip():
            raise ValueError("asset valuation unit must not be blank")
        for field_name in (
            "total_liabilities",
            "preferred_claims",
            "diluted_shares",
        ):
            _require_finite(getattr(self, field_name), field_name)
        expected_shares_unit = _share_count_unit(self.unit)
        if self.diluted_shares_unit.strip().casefold() != expected_shares_unit:
            raise ValueError(
                f"diluted_shares_unit must be {expected_shares_unit!r} "
                f"for monetary unit {self.unit!r}"
            )
        return self

    @property
    def adjusted_asset_value(self) -> Decimal:
        """Sum explicitly supplied adjusted asset values."""
        return sum(
            (asset.adjusted_value for asset in self.assets), Decimal("0")
        )

    @property
    def net_asset_value(self) -> Decimal:
        """Adjusted assets less liabilities and preferred claims."""
        return (
            self.adjusted_asset_value
            - self.total_liabilities
            - self.preferred_claims
        )

    @property
    def value_per_share(self) -> Decimal:
        """Net asset value divided by diluted shares."""
        return self.net_asset_value / self.diluted_shares


class EarningsAdjustment(BaseModel):
    """One signed adjustment from reported to sustainable operating earnings."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    description: str = Field(min_length=1)
    amount: Decimal
    rationale: str = Field(min_length=1)

    @model_validator(mode="after")
    def require_finite_amount(self) -> "EarningsAdjustment":
        _require_finite(self.amount, "amount")
        return self


class EarningsPowerValuation(FlattenKnowledge):
    """No-growth earnings-power valuation with explicit normalization inputs.

    Maintenance capex is deducted after tax to keep the tax treatment explicit
    and avoid silently assuming a tax shield.
    """

    item_type: Literal["earnings_power_valuation"] = "earnings_power_valuation"

    company: str = Field(min_length=1)
    reported_operating_earnings: Decimal
    adjustments: list[EarningsAdjustment] = Field(default_factory=list)
    normalized_tax_rate: Decimal = Field(ge=0, le=1)
    maintenance_capex_after_tax: Decimal = Field(ge=0)
    capitalization_rate: Decimal = Field(gt=0, le=1)
    net_debt: Decimal
    diluted_shares: Decimal = Field(gt=0)

    @model_validator(mode="after")
    def require_company(self) -> "EarningsPowerValuation":
        if not self.company.strip():
            raise ValueError("earnings-power company must not be blank")
        for field_name in (
            "reported_operating_earnings",
            "normalized_tax_rate",
            "maintenance_capex_after_tax",
            "capitalization_rate",
            "net_debt",
            "diluted_shares",
        ):
            _require_finite(getattr(self, field_name), field_name)
        return self

    @property
    def normalized_operating_earnings(self) -> Decimal:
        """Reported operating earnings plus signed normalization adjustments."""
        return self.reported_operating_earnings + sum(
            (adjustment.amount for adjustment in self.adjustments), Decimal("0")
        )

    @property
    def normalized_after_tax_earnings(self) -> Decimal:
        """Normalized operating earnings after the explicit tax rate."""
        return self.normalized_operating_earnings * (
            Decimal("1") - self.normalized_tax_rate
        )

    @property
    def sustainable_earnings(self) -> Decimal:
        """After-tax earnings less explicitly estimated maintenance capex."""
        return (
            self.normalized_after_tax_earnings
            - self.maintenance_capex_after_tax
        )

    @property
    def enterprise_value(self) -> Decimal:
        """No-growth earnings power capitalized at the supplied rate."""
        return self.sustainable_earnings / self.capitalization_rate

    @property
    def equity_value(self) -> Decimal:
        """Enterprise value less net debt; negative net debt is net cash."""
        return self.enterprise_value - self.net_debt

    @property
    def value_per_share(self) -> Decimal:
        """Equity value divided by diluted shares."""
        return self.equity_value / self.diluted_shares


class GreenwaldEvidenceReference(BaseModel):
    """Reference one dossier observation used by an assessment."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    evidence_id: str = Field(min_length=1)
    relationship: Literal["supports", "contradicts", "context"]
    interpretation: str = Field(min_length=1)

    @model_validator(mode="after")
    def require_nonblank_reference(self) -> "GreenwaldEvidenceReference":
        for field_name in ("evidence_id", "interpretation"):
            if not getattr(self, field_name).strip():
                raise ValueError(f"{field_name} must not be blank")
        return self


class GreenwaldDerivedValue(BaseModel):
    """A reproducible calculation linked to its underlying dossier evidence."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    name: str = Field(min_length=1)
    value: Decimal
    unit: str = Field(min_length=1)
    formula: str = Field(min_length=1)
    input_evidence_ids: list[str] = Field(min_length=1)
    period: str | None = None

    @model_validator(mode="after")
    def require_unique_inputs(self) -> "GreenwaldDerivedValue":
        """Reject non-finite results and duplicate source references."""
        _require_finite(self.value, "value")
        for field_name in ("name", "unit", "formula", "period"):
            value = getattr(self, field_name)
            if value is not None and not value.strip():
                raise ValueError(f"{field_name} must not be blank")
        if any(not value.strip() for value in self.input_evidence_ids):
            raise ValueError("input_evidence_ids must not contain blank values")
        if len(self.input_evidence_ids) != len(set(self.input_evidence_ids)):
            raise ValueError("input_evidence_ids must be unique")
        return self


class GreenwaldAnalystAssumption(BaseModel):
    """An explicit analyst input that must not be presented as an SEC fact."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    name: str = Field(min_length=1)
    value: str = Field(min_length=1)
    unit: str | None = None
    rationale: str = Field(min_length=1)
    as_of: datetime
    source: SourceRef

    @model_validator(mode="after")
    def require_nonblank_assumption_fields(
        self,
    ) -> "GreenwaldAnalystAssumption":
        for field_name in ("name", "value", "rationale", "unit"):
            value = getattr(self, field_name)
            if value is not None and not value.strip():
                raise ValueError(f"{field_name} must not be blank")
        return self


class GreenwaldExternalRequirement(BaseModel):
    """An external research requirement and its resolution state."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    description: str = Field(min_length=1)
    reason: str = Field(min_length=1)
    status: Literal["outstanding", "provided"] = "outstanding"
    evidence_ids: list[str] = Field(default_factory=list)

    @model_validator(mode="after")
    def require_evidence_when_provided(self) -> "GreenwaldExternalRequirement":
        """Require traceable evidence before marking a requirement provided."""
        for field_name in ("description", "reason"):
            if not getattr(self, field_name).strip():
                raise ValueError(f"{field_name} must not be blank")
        if any(not value.strip() for value in self.evidence_ids):
            raise ValueError("evidence_ids must not contain blank values")
        if self.status == "provided" and not self.evidence_ids:
            raise ValueError(
                "evidence_ids are required when status is 'provided'"
            )
        if len(self.evidence_ids) != len(set(self.evidence_ids)):
            raise ValueError("evidence_ids must be unique")
        return self


class GreenwaldAssessment(FlattenKnowledge):
    """Criterion-level assessment with explicit evidence and uncertainty.

    This is an auditable research conclusion, not an aggregate Greenwald score.
    SEC evidence, derived calculations, analyst assumptions and external
    research requirements remain separate typed collections.
    """

    item_type: Literal["greenwald_assessment"] = "greenwald_assessment"

    company: str = Field(min_length=1)
    criterion: Literal[
        "asset_value",
        "liabilities_and_claims",
        "earnings_power",
        "maintenance_and_reinvestment",
        "franchise_quality",
        "management_and_governance",
        "growth",
    ]
    status: Literal["supported", "contradicted", "incomplete", "not_assessed"]
    summary: str = Field(min_length=1)
    evidence: list[GreenwaldEvidenceReference] = Field(default_factory=list)
    derived_values: list[GreenwaldDerivedValue] = Field(default_factory=list)
    assumptions: list[GreenwaldAnalystAssumption] = Field(default_factory=list)
    external_requirements: list[GreenwaldExternalRequirement] = Field(
        default_factory=list
    )
    limitations: list[str] = Field(default_factory=list)

    @model_validator(mode="after")
    def validate_evidence_traceability(self) -> "GreenwaldAssessment":
        """Ensure calculations only cite evidence attached to this assessment."""
        if not self.company.strip():
            raise ValueError("assessment company must not be blank")
        if not self.summary.strip():
            raise ValueError("assessment summary must not be blank")
        if any(not item.strip() for item in self.limitations):
            raise ValueError(
                "assessment limitations must not contain blank values"
            )
        assumption_names = [item.name for item in self.assumptions]
        if len(assumption_names) != len(set(assumption_names)):
            raise ValueError("assessment assumption names must be unique")
        evidence_ids = {item.evidence_id for item in self.evidence}
        if len(evidence_ids) != len(self.evidence):
            raise ValueError("evidence references must have unique evidence_id")
        for value in self.derived_values:
            missing = set(value.input_evidence_ids) - evidence_ids
            if missing:
                raise ValueError(
                    "derived value references evidence not attached to "
                    f"the assessment: {sorted(missing)}"
                )
        evidence_by_id = {item.evidence_id: item for item in self.evidence}
        for requirement in self.external_requirements:
            missing = set(requirement.evidence_ids) - evidence_ids
            if missing:
                raise ValueError(
                    "external requirement references evidence not attached "
                    f"to the assessment: {sorted(missing)}"
                )
            if requirement.status == "provided" and not any(
                evidence_by_id[evidence_id].relationship == "supports"
                for evidence_id in requirement.evidence_ids
            ):
                raise ValueError(
                    "provided external requirements require supporting evidence"
                )
        if self.status == "supported" and not any(
            item.relationship == "supports" for item in self.evidence
        ):
            raise ValueError(
                "supported assessments require supporting evidence"
            )
        if self.status == "contradicted" and not any(
            item.relationship == "contradicts" for item in self.evidence
        ):
            raise ValueError(
                "contradicted assessments require contradicting evidence"
            )
        return self


class GreenwaldAccountingAdjustment(BaseModel):
    """Signed normalization adjustment with explicit provenance."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    description: str = Field(min_length=1)
    amount: Decimal
    unit: str = Field(min_length=1)
    period: str = Field(min_length=1)
    rationale: str = Field(min_length=1)
    evidence_ids: list[str] = Field(default_factory=list)
    assumption_names: list[str] = Field(default_factory=list)

    @model_validator(mode="after")
    def require_provenance(self) -> "GreenwaldAccountingAdjustment":
        """Require finite amounts and evidence or an explicit assumption."""
        _require_finite(self.amount, "amount")
        for field_name in ("description", "unit", "period", "rationale"):
            if not getattr(self, field_name).strip():
                raise ValueError(f"adjustment {field_name} must not be blank")
        for field_name in ("evidence_ids", "assumption_names"):
            values = getattr(self, field_name)
            if any(not value.strip() for value in values):
                raise ValueError(
                    f"adjustment {field_name} must not contain blank values"
                )
        if not self.evidence_ids and not self.assumption_names:
            raise ValueError(
                "an adjustment requires evidence_ids or assumption_names"
            )
        if len(self.evidence_ids) != len(set(self.evidence_ids)):
            raise ValueError("adjustment evidence_ids must be unique")
        if len(self.assumption_names) != len(set(self.assumption_names)):
            raise ValueError("adjustment assumption_names must be unique")
        return self


class GreenwaldNormalizedMetric(BaseModel):
    """One selected reported metric plus explicit signed normalization items."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    name: str = Field(min_length=1)
    reported_value: Decimal
    unit: str = Field(min_length=1)
    period: str = Field(min_length=1)
    # Period of the selected reported_value; differs from period when the
    # normalized metric is rolled forward to a later LTM or forecast basis.
    reported_period: str | None = None
    evidence_ids: list[str] = Field(min_length=1)
    selection_rationale: str = Field(min_length=1)
    adjustments: list[GreenwaldAccountingAdjustment] = Field(
        default_factory=list
    )

    @model_validator(mode="after")
    def require_comparable_adjustments(self) -> "GreenwaldNormalizedMetric":
        """Require finite inputs and adjustments on the same target basis."""
        _require_finite(self.reported_value, "reported_value")
        for field_name in ("name", "unit", "period", "selection_rationale"):
            if not getattr(self, field_name).strip():
                raise ValueError(
                    f"normalized metric {field_name} must not be blank"
                )
        if any(not value.strip() for value in self.evidence_ids):
            raise ValueError(
                "metric evidence_ids must not contain blank values"
            )
        if len(self.evidence_ids) != len(set(self.evidence_ids)):
            raise ValueError("metric evidence_ids must be unique")
        if (
            self.reported_period is not None
            and not self.reported_period.strip()
        ):
            raise ValueError("reported_period must not be blank")
        for adjustment in self.adjustments:
            if adjustment.unit != self.unit:
                raise ValueError(
                    "normalization adjustment unit must match metric unit"
                )
            if adjustment.period != self.period:
                raise ValueError(
                    "normalization adjustment period must match metric period"
                )
        return self

    @property
    def normalized_value(self) -> Decimal:
        """Return reported value plus signed, explicitly documented adjustments."""
        return self.reported_value + sum(
            (item.amount for item in self.adjustments), Decimal("0")
        )


class GreenwaldAccountingNormalization(FlattenKnowledge):
    """Auditable normalized accounting inputs for one issuer and period set.

    This artifact records analyst selections and adjustments; it does not
    choose authoritative SEC facts or resolve comparison candidates.
    """

    item_type: Literal["greenwald_accounting_normalization"] = (
        "greenwald_accounting_normalization"
    )

    company: str = Field(min_length=1)
    metrics: list[GreenwaldNormalizedMetric] = Field(min_length=1)
    evidence: list[GreenwaldEvidenceReference] = Field(min_length=1)
    assumptions: list[GreenwaldAnalystAssumption] = Field(default_factory=list)
    unresolved_comparison_ids: list[str] = Field(default_factory=list)

    @model_validator(mode="after")
    def validate_normalization_traceability(
        self,
    ) -> "GreenwaldAccountingNormalization":
        """Validate all selections and adjustments against attached provenance."""
        if not self.company.strip():
            raise ValueError("normalization company must not be blank")
        if any(not value.strip() for value in self.unresolved_comparison_ids):
            raise ValueError(
                "unresolved_comparison_ids must not contain blank values"
            )
        evidence_ids = {item.evidence_id for item in self.evidence}
        assumptions_by_name = {item.name: item for item in self.assumptions}
        assumption_names = set(assumptions_by_name)
        if len(evidence_ids) != len(self.evidence):
            raise ValueError("evidence references must have unique evidence_id")
        if len(assumption_names) != len(self.assumptions):
            raise ValueError("analyst assumption names must be unique")
        for assumption in self.assumptions:
            if assumption.as_of != self.as_of:
                raise ValueError(
                    f"analyst assumption {assumption.name!r} must match "
                    "normalization cutoff"
                )
        metric_keys = [
            (item.name, item.period, item.unit) for item in self.metrics
        ]
        if len(metric_keys) != len(set(metric_keys)):
            raise ValueError(
                "normalized metric name/period/unit keys must be unique"
            )
        for metric in self.metrics:
            missing = set(metric.evidence_ids) - evidence_ids
            if missing:
                raise ValueError(
                    "metric references evidence not attached to the "
                    f"normalization: {sorted(missing)}"
                )
            if len(metric.evidence_ids) != len(set(metric.evidence_ids)):
                raise ValueError("metric evidence_ids must be unique")
            if not any(
                item.evidence_id in metric.evidence_ids
                and item.relationship == "supports"
                for item in self.evidence
            ):
                raise ValueError(
                    "normalized metric requires at least one supporting evidence reference"
                )
            for adjustment in metric.adjustments:
                if (
                    adjustment.unit != metric.unit
                    or adjustment.period != metric.period
                ):
                    raise ValueError(
                        "adjustment unit and period must match "
                        "the normalized metric"
                    )
                missing_evidence = set(adjustment.evidence_ids) - evidence_ids
                missing_assumptions = (
                    set(adjustment.assumption_names) - assumption_names
                )
                if missing_evidence or missing_assumptions:
                    raise ValueError(
                        "adjustment references unattached provenance: "
                        f"evidence={sorted(missing_evidence)}, "
                        f"assumptions={sorted(missing_assumptions)}"
                    )
                for assumption_name in adjustment.assumption_names:
                    assumption = assumptions_by_name[assumption_name]
                    if (
                        assumption.unit is None
                        or assumption.unit.strip().casefold()
                        != adjustment.unit.strip().casefold()
                    ):
                        raise ValueError(
                            f"adjustment assumption {assumption_name!r} "
                            f"must use unit {adjustment.unit!r}"
                        )
        if len(self.unresolved_comparison_ids) != len(
            set(self.unresolved_comparison_ids)
        ):
            raise ValueError("unresolved_comparison_ids must be unique")
        return self
