"""Evidence-linked bridge from explicit asset inputs into Greenwald NAV."""

from datetime import datetime
from decimal import Decimal, InvalidOperation
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from quantmind.knowledge._base import SourceRef
from quantmind.knowledge.greenwald import (
    AssetValuation,
    AssetValueLine,
    GreenwaldAnalystAssumption,
    GreenwaldEvidenceReference,
    _share_count_unit,
)


class GreenwaldAssetValueInput(BaseModel):
    """One asset input with source evidence and optional valuation assumption."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    name: str = Field(min_length=1)
    reported_value: Decimal = Field(ge=0)
    adjusted_value: Decimal = Field(ge=0)
    adjustment_rationale: str | None = None
    evidence_ids: list[str] = Field(min_length=1)
    adjustment_assumption_name: str | None = None

    @model_validator(mode="after")
    def validate_adjustment_provenance(self) -> "GreenwaldAssetValueInput":
        """Require a rationale and named assumption for non-reported values."""
        if not self.name.strip():
            raise ValueError("asset input name must not be blank")
        if any(not evidence_id.strip() for evidence_id in self.evidence_ids):
            raise ValueError("asset evidence_ids must not contain blank values")
        if len(self.evidence_ids) != len(set(self.evidence_ids)):
            raise ValueError("asset evidence_ids must be unique")
        if (
            self.adjustment_assumption_name is not None
            and not self.adjustment_assumption_name.strip()
        ):
            raise ValueError(
                "asset adjustment assumption name must not be blank"
            )
        changed = self.adjusted_value != self.reported_value
        if changed and not (self.adjustment_rationale or "").strip():
            raise ValueError(
                "asset adjustments require an adjustment_rationale"
            )
        if changed and not self.adjustment_assumption_name:
            raise ValueError(
                "asset adjustments require an adjustment_assumption_name"
            )
        if not changed and self.adjustment_assumption_name:
            raise ValueError(
                "unchanged asset values must not bind an adjustment assumption"
            )
        return self


class GreenwaldAssetValueBridge(BaseModel):
    """Asset valuation, reporting period and all source/assumption lineage."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    item_type: Literal["greenwald_asset_value_bridge"] = (
        "greenwald_asset_value_bridge"
    )
    unit: str = Field(min_length=1)
    period: str = Field(min_length=1)
    diluted_shares_unit: str = Field(min_length=1)
    valuation: AssetValuation
    # Retain the input-to-evidence mapping per asset line; the nested
    # AssetValuation intentionally remains a compact calculation artifact.
    asset_inputs: list[GreenwaldAssetValueInput] = Field(default_factory=list)
    evidence_ids: list[str] = Field(min_length=1)
    assumption_names: list[str] = Field(default_factory=list)
    unresolved_comparison_ids: list[str] = Field(default_factory=list)

    @model_validator(mode="after")
    def require_unique_lineage(self) -> "GreenwaldAssetValueBridge":
        """Reject duplicated lineage and invalid monetary/share units."""
        if not self.period.strip():
            raise ValueError("asset valuation period must not be blank")
        if (
            self.period.strip().casefold()
            != self.valuation.period.strip().casefold()
        ):
            raise ValueError(
                "bridge period must match nested asset valuation period"
            )
        if not self.unit.strip():
            raise ValueError("asset valuation unit must not be blank")
        if (
            self.valuation.unit.strip().casefold()
            != self.unit.strip().casefold()
        ):
            raise ValueError(
                "bridge unit must match the nested asset valuation unit"
            )
        if (
            self.valuation.diluted_shares_unit.strip().casefold()
            != self.diluted_shares_unit.strip().casefold()
        ):
            raise ValueError(
                "bridge diluted_shares_unit must match the nested asset valuation"
            )
        expected_shares_unit = _share_count_unit(self.unit)
        if self.diluted_shares_unit.strip().casefold() != expected_shares_unit:
            raise ValueError(
                f"diluted_shares_unit must be {expected_shares_unit!r} "
                f"for monetary unit {self.unit!r}"
            )
        for field_name in (
            "evidence_ids",
            "assumption_names",
            "unresolved_comparison_ids",
        ):
            values = getattr(self, field_name)
            if any(not value.strip() for value in values):
                raise ValueError(f"{field_name} must not contain blank values")
            if len(values) != len(set(values)):
                raise ValueError(f"{field_name} must be unique")
        has_adjusted_assets = any(
            asset.adjusted_value != asset.reported_value
            for asset in self.valuation.assets
        )
        if has_adjusted_assets and not self.asset_inputs:
            raise ValueError(
                "adjusted asset values require per-asset input lineage"
            )
        if self.asset_inputs:
            if len(self.asset_inputs) != len(self.valuation.assets):
                raise ValueError(
                    "asset_inputs must align one-to-one with valuation assets"
                )
            for asset_input, asset_line in zip(
                self.asset_inputs, self.valuation.assets, strict=True
            ):
                if (
                    asset_input.name != asset_line.name
                    or asset_input.reported_value != asset_line.reported_value
                    or asset_input.adjusted_value != asset_line.adjusted_value
                    or asset_input.adjustment_rationale
                    != asset_line.adjustment_rationale
                ):
                    raise ValueError(
                        "asset_inputs must match the nested valuation asset lines"
                    )
                if not set(asset_input.evidence_ids).issubset(
                    self.evidence_ids
                ):
                    raise ValueError(
                        "asset input evidence IDs must be included in bridge evidence_ids"
                    )
                if (
                    asset_input.adjustment_assumption_name
                    and asset_input.adjustment_assumption_name
                    not in self.assumption_names
                ):
                    raise ValueError(
                        "asset input adjustment assumption must be included "
                        "in bridge assumption_names"
                    )
        return self


def build_greenwald_asset_value_bridge(
    *,
    as_of: datetime,
    source: SourceRef,
    company: str,
    valuation_basis: Literal["liquidation", "reproduction"],
    business_viability: Literal["viable", "non_viable", "uncertain"],
    unit: str,
    period: str,
    assets: list[GreenwaldAssetValueInput],
    total_liabilities: Decimal,
    total_liabilities_evidence_ids: list[str],
    preferred_claims: Decimal,
    preferred_claims_evidence_ids: list[str],
    diluted_shares: Decimal,
    diluted_shares_unit: str,
    diluted_shares_evidence_ids: list[str],
    evidence: list[GreenwaldEvidenceReference],
    assumptions: list[GreenwaldAnalystAssumption],
    unresolved_comparison_ids: list[str] | None = None,
) -> GreenwaldAssetValueBridge:
    """Build NAV from explicit asset marks and attached evidence/assumptions.

    Each asset must cite source evidence. A changed asset mark must additionally
    bind to an attached numeric analyst assumption equal to the signed
    adjustment. Liabilities, preferred claims and diluted shares must cite
    attached evidence. The reporting period is the financial period of the
    balance-sheet observations and must be comparable with the EPV period.
    The function does not infer liquidation haircuts,
    reproduction costs, business viability or missing source values.
    """
    if not assets:
        raise ValueError("at least one asset input is required")
    asset_names = [asset.name for asset in assets]
    if len(asset_names) != len(set(asset_names)):
        raise ValueError("asset names must be unique within a valuation")
    evidence_by_id = {item.evidence_id: item for item in evidence}
    if len(evidence_by_id) != len(evidence):
        raise ValueError("evidence references must have unique evidence_id")
    assumptions_by_name = {item.name: item for item in assumptions}
    if len(assumptions_by_name) != len(assumptions):
        raise ValueError("analyst assumptions must have unique names")

    evidence_ids: list[str] = []
    assumption_names: list[str] = []

    def require_evidence(ids: list[str], field_name: str) -> None:
        if not ids:
            raise ValueError(f"{field_name} requires at least one evidence ID")
        missing = set(ids) - set(evidence_by_id)
        if missing:
            raise ValueError(
                f"{field_name} references unattached evidence: {sorted(missing)}"
            )
        if len(ids) != len(set(ids)):
            raise ValueError(f"{field_name} evidence IDs must be unique")
        contradicting = sorted(
            evidence_id
            for evidence_id in ids
            if evidence_by_id[evidence_id].relationship == "contradicts"
        )
        if contradicting:
            raise ValueError(
                f"{field_name} references contradicting evidence: {contradicting}"
            )
        if not any(
            evidence_by_id[evidence_id].relationship == "supports"
            for evidence_id in ids
        ):
            raise ValueError(
                f"{field_name} requires at least one supporting evidence reference"
            )
        evidence_ids.extend(ids)

    asset_lines: list[AssetValueLine] = []
    for asset in assets:
        require_evidence(asset.evidence_ids, f"asset {asset.name!r}")
        changed = asset.adjusted_value != asset.reported_value
        if changed:
            name = asset.adjustment_assumption_name
            assumption = assumptions_by_name.get(name or "")
            if assumption is None:
                raise ValueError(
                    f"asset adjustment assumption {name!r} is not attached"
                )
            try:
                recorded_amount = Decimal(assumption.value)
            except (InvalidOperation, ValueError) as exc:
                raise ValueError(
                    f"asset adjustment assumption {name!r} must be numeric"
                ) from exc
            adjustment = asset.adjusted_value - asset.reported_value
            if recorded_amount != adjustment:
                raise ValueError(
                    f"asset adjustment assumption {name!r} does not match "
                    f"the signed adjustment for {asset.name!r}"
                )
            if (
                assumption.unit is None
                or assumption.unit.strip().casefold() != unit.strip().casefold()
            ):
                raise ValueError(
                    f"asset adjustment assumption {name!r} must use unit {unit!r}"
                )
            if assumption.as_of != as_of:
                raise ValueError(
                    f"asset adjustment assumption {name!r} must match valuation cutoff"
                )
            assumption_names.append(name or "")
        asset_lines.append(
            AssetValueLine(
                name=asset.name,
                reported_value=asset.reported_value,
                adjusted_value=asset.adjusted_value,
                adjustment_rationale=asset.adjustment_rationale,
            )
        )

    require_evidence(total_liabilities_evidence_ids, "total_liabilities")
    require_evidence(preferred_claims_evidence_ids, "preferred_claims")
    require_evidence(diluted_shares_evidence_ids, "diluted_shares")

    valuation = AssetValuation(
        as_of=as_of,
        source=source,
        company=company,
        valuation_basis=valuation_basis,
        business_viability=business_viability,
        period=period,
        unit=unit,
        diluted_shares_unit=diluted_shares_unit,
        assets=asset_lines,
        total_liabilities=total_liabilities,
        preferred_claims=preferred_claims,
        diluted_shares=diluted_shares,
    )
    return GreenwaldAssetValueBridge(
        unit=unit,
        period=period,
        diluted_shares_unit=diluted_shares_unit,
        valuation=valuation,
        asset_inputs=assets,
        evidence_ids=list(dict.fromkeys(evidence_ids)),
        assumption_names=list(dict.fromkeys(assumption_names)),
        unresolved_comparison_ids=unresolved_comparison_ids or [],
    )
