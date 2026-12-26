"""Portable, integrity-checked export and replay for Greenwald case bundles."""

from __future__ import annotations

import hashlib
import json
import os
import tempfile
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict, model_validator

from quantmind.knowledge.greenwald import GreenwaldAccountingNormalization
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
from quantmind.knowledge.greenwald_research_case import GreenwaldResearchCase
from quantmind.knowledge.greenwald_scenarios import (
    GreenwaldValuationScenarioResult,
)
from quantmind.knowledge.greenwald_valuation import GreenwaldEarningsPowerBridge

_ARTIFACT_MODEL_TYPES: dict[str, type[BaseModel]] = {
    "normalization": GreenwaldAccountingNormalization,
    "asset_value": GreenwaldAssetValueBridge,
    "earnings_power": GreenwaldEarningsPowerBridge,
    "franchise_value": GreenwaldFranchiseValueAnalysis,
    "scenario": GreenwaldValuationScenarioResult,
    "margin_of_safety": GreenwaldMarginOfSafetyAnalysis,
    "evidence_comparison": GreenwaldEvidenceComparison,
}


def _canonical_model_json(model: BaseModel) -> str:
    """Serialize a typed artifact without float conversion or unstable keys."""
    return json.dumps(
        model.model_dump(mode="json"),
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
        allow_nan=False,
    )


class GreenwaldCaseBundleArtifact(BaseModel):
    """One typed calculation/review artifact linked to a manifest reference."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    artifact_type: Literal[
        "normalization",
        "asset_value",
        "earnings_power",
        "franchise_value",
        "scenario",
        "margin_of_safety",
        "evidence_comparison",
    ]
    artifact_id: str
    content_sha256: str
    payload_json: str

    @model_validator(mode="after")
    def validate_payload(self) -> "GreenwaldCaseBundleArtifact":
        if not self.artifact_id.strip():
            raise ValueError("artifact_id must not be blank")
        if len(self.content_sha256) != 64 or any(
            char not in "0123456789abcdef" for char in self.content_sha256
        ):
            raise ValueError(
                "artifact content_sha256 must be lowercase SHA-256"
            )
        if (
            hashlib.sha256(self.payload_json.encode("utf-8")).hexdigest()
            != self.content_sha256
        ):
            raise ValueError("artifact content_sha256 does not match payload")
        model_type = _ARTIFACT_MODEL_TYPES[self.artifact_type]
        payload = model_type.model_validate_json(self.payload_json)
        if _canonical_model_json(payload) != self.payload_json:
            raise ValueError("artifact payload JSON is not canonical")
        return self

    @classmethod
    def from_model(
        cls,
        *,
        artifact_type: Literal[
            "normalization",
            "asset_value",
            "earnings_power",
            "franchise_value",
            "scenario",
            "margin_of_safety",
            "evidence_comparison",
        ],
        artifact_id: str,
        payload: BaseModel,
    ) -> "GreenwaldCaseBundleArtifact":
        """Build a hash-checked wrapper from an existing typed domain model."""
        expected_type = _ARTIFACT_MODEL_TYPES[artifact_type]
        if not isinstance(payload, expected_type):
            raise TypeError(
                f"{artifact_type} payload must be {expected_type.__name__}"
            )
        payload_json = _canonical_model_json(payload)
        return cls(
            artifact_type=artifact_type,
            artifact_id=artifact_id,
            content_sha256=hashlib.sha256(
                payload_json.encode("utf-8")
            ).hexdigest(),
            payload_json=payload_json,
        )

    def model_payload(self) -> BaseModel:
        """Return the validated domain model represented by this payload."""
        return _ARTIFACT_MODEL_TYPES[self.artifact_type].model_validate_json(
            self.payload_json
        )


class GreenwaldCaseBundleArchive(BaseModel):
    """Versioned portable envelope for a manifest and its typed artifacts."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    bundle_format_version: Literal["1.0", "1.1"] = "1.1"
    case_sha256: str
    case: GreenwaldResearchCase
    artifacts: tuple[GreenwaldCaseBundleArtifact, ...] = ()

    @model_validator(mode="after")
    def validate_archive_integrity(self) -> "GreenwaldCaseBundleArchive":
        if self.case_sha256 != self.case.content_sha256:
            raise ValueError(
                "case_sha256 does not match canonical case content"
            )
        if self.bundle_format_version == "1.0":
            if self.artifacts:
                raise ValueError(
                    "bundle format 1.0 cannot contain typed artifact payloads"
                )
            return self

        references = {
            reference.artifact_id: reference
            for reference in self.case.artifacts
        }
        typed_references = {
            artifact_id: reference
            for artifact_id, reference in references.items()
            if reference.artifact_type != "other"
        }
        artifact_ids = [artifact.artifact_id for artifact in self.artifacts]
        if len(artifact_ids) != len(set(artifact_ids)):
            raise ValueError("bundle artifact IDs must be unique")
        if set(artifact_ids) != set(typed_references):
            raise ValueError(
                "typed artifact payloads must cover exactly the "
                "typed manifest references"
            )

        evidence_ids = {item.evidence_id for item in self.case.evidence}
        assumption_names = {item.name for item in self.case.assumptions}
        for artifact in self.artifacts:
            reference = typed_references[artifact.artifact_id]
            if (
                reference.reporting_period is not None
                and reference.reporting_period != self.case.reporting_period
            ):
                raise ValueError(
                    "bundle artifact reporting period does not match case"
                )
            if (
                reference.currency is not None
                and reference.currency != self.case.currency
            ):
                raise ValueError("bundle artifact currency does not match case")
            if (
                reference.share_unit is not None
                and reference.share_unit != self.case.share_unit
            ):
                raise ValueError(
                    "bundle artifact share unit does not match case"
                )
            if artifact.artifact_type != reference.artifact_type:
                raise ValueError(
                    "bundle artifact type does not match manifest reference"
                )
            if artifact.content_sha256 != reference.content_sha256:
                raise ValueError(
                    "bundle artifact hash does not match manifest reference"
                )
            payload = artifact.model_payload()
            company = getattr(payload, "company", None)
            if (
                company is not None
                and company.casefold() != self.case.issuer_name.casefold()
            ):
                raise ValueError(
                    "bundle artifact company does not match case issuer"
                )
            issuer_cik = getattr(payload, "issuer_cik", None)
            if issuer_cik is not None and issuer_cik != self.case.issuer_cik:
                raise ValueError(
                    "bundle artifact issuer CIK does not match case issuer"
                )
            period = getattr(payload, "period", None)
            if (
                period is not None
                and reference.reporting_period is not None
                and period != reference.reporting_period
            ):
                raise ValueError(
                    "bundle artifact period does not match manifest reference"
                )
            unit = getattr(payload, "unit", None)
            if (
                unit is not None
                and reference.unit is not None
                and unit != reference.unit
            ):
                raise ValueError(
                    "bundle artifact unit does not match manifest reference"
                )
            currency = getattr(payload, "currency", None)
            if (
                currency is not None
                and reference.currency is not None
                and currency != reference.currency
            ):
                raise ValueError(
                    "bundle artifact currency does not match manifest reference"
                )
            share_unit = getattr(payload, "diluted_shares_unit", None)
            if (
                share_unit is not None
                and reference.share_unit is not None
                and share_unit != reference.share_unit
            ):
                raise ValueError(
                    "bundle artifact share unit does not match manifest reference"
                )
            artifact_evidence_ids = set(getattr(payload, "evidence_ids", ()))
            for evidence in getattr(payload, "evidence", ()):
                evidence_id = getattr(evidence, "evidence_id", None)
                if evidence_id is not None:
                    artifact_evidence_ids.add(evidence_id)
            for field_name in (
                "left_evidence_id",
                "right_evidence_id",
                "market_price_evidence_id",
            ):
                value = getattr(payload, field_name, None)
                if value is not None:
                    artifact_evidence_ids.add(value)
            artifact_evidence_ids.update(
                getattr(payload, "valuation_evidence_ids", ())
            )
            if not artifact_evidence_ids.issubset(evidence_ids):
                raise ValueError(
                    "bundle artifact references evidence absent from case"
                )
            artifact_assumptions = set(getattr(payload, "assumption_names", ()))
            artifact_assumptions.update(
                assumption.name
                for assumption in getattr(payload, "assumptions", ())
            )
            if not artifact_assumptions.issubset(assumption_names):
                raise ValueError(
                    "bundle artifact references assumptions absent from case"
                )
        return self

    def canonical_json(self) -> str:
        """Return deterministic archive JSON with no volatile export metadata."""
        payload = self.model_dump(mode="json")
        payload["case"] = json.loads(self.case.canonical_json())
        if self.bundle_format_version == "1.0":
            payload.pop("artifacts", None)
        return json.dumps(
            payload,
            sort_keys=True,
            separators=(",", ":"),
            ensure_ascii=False,
            allow_nan=False,
        )


def export_greenwald_case_bundle(
    case: GreenwaldResearchCase,
    destination: str | Path,
    *,
    artifacts: tuple[GreenwaldCaseBundleArtifact, ...] = (),
) -> GreenwaldCaseBundleArchive:
    """Atomically export the manifest and all referenced typed artifacts.

    Raw SEC files are deliberately not copied into this archive. The case
    manifest retains immutable source-snapshot, source-manifest and external
    artifact hashes/locators so the source archive remains authoritative.
    """
    archive = GreenwaldCaseBundleArchive(
        bundle_format_version="1.1",
        case_sha256=case.content_sha256,
        case=case,
        artifacts=artifacts,
    )
    target = Path(destination)
    target.parent.mkdir(parents=True, exist_ok=True)
    temporary_path: str | None = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="w",
            encoding="utf-8",
            newline="",
            dir=target.parent,
            prefix=f".{target.name}.",
            suffix=".tmp",
            delete=False,
        ) as temporary:
            temporary_path = temporary.name
            temporary.write(archive.canonical_json())
            temporary.flush()
            os.fsync(temporary.fileno())
        os.replace(temporary_path, target)
        temporary_path = None
    finally:
        if temporary_path is not None:
            try:
                os.unlink(temporary_path)
            except FileNotFoundError:
                pass
    return archive


def load_greenwald_case_bundle_archive(
    source: str | Path,
    *,
    expected_case_sha256: str | None = None,
) -> GreenwaldCaseBundleArchive:
    """Load a canonical archive and verify its manifest and typed artifacts."""
    payload = Path(source).read_text(encoding="utf-8")
    archive = GreenwaldCaseBundleArchive.model_validate_json(payload)
    if archive.canonical_json() != payload:
        raise ValueError("case bundle JSON is not in canonical form")
    if (
        expected_case_sha256 is not None
        and archive.case_sha256 != expected_case_sha256
    ):
        raise ValueError("case bundle hash does not match expected SHA-256")
    return archive


def load_greenwald_case_bundle(
    source: str | Path,
    *,
    expected_case_sha256: str | None = None,
) -> GreenwaldResearchCase:
    """Load and verify an archive, returning its canonical case manifest."""
    return load_greenwald_case_bundle_archive(
        source,
        expected_case_sha256=expected_case_sha256,
    ).case
