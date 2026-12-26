"""Versioned, provenance-preserving Greenwald research-case manifests."""

from __future__ import annotations

import hashlib
import json
import re
from datetime import date, datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

_MARKET_OBSERVATION_ADDITIVE_FIELDS = (
    "price_basis",
    "provider_close",
    "adjusted_close",
    "provider_symbol",
    "exchange",
    "exchange_timezone",
    "dividends",
    "stock_splits",
    "retrieved_at",
)

from . import _base, greenwald, greenwald_validation

_SHA256_PATTERN = re.compile(r"^[0-9a-f]{64}$")
_CIK_PATTERN = re.compile(r"^\d{10}$")
_CURRENCY_PATTERN = re.compile(r"^[A-Z]{3}$")


class GreenwaldCaseSourceFamily(BaseModel):
    """Collection state and source hashes for one research source family."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    source_family: str = Field(min_length=1)
    status: Literal[
        "collected", "partial", "unavailable", "not_collected", "not_applicable"
    ]
    records_collected: int | None = Field(default=None, ge=0)
    source_hashes: tuple[str, ...] = ()
    warnings: tuple[str, ...] = ()
    forms: tuple[str, ...] = ()
    start_date: date | None = None
    end_date: date | None = None
    record_limit: int | None = Field(default=None, ge=0)
    source_urls: tuple[str, ...] = ()
    auto_discovered: bool = False

    @model_validator(mode="after")
    def validate_collection_state(self) -> "GreenwaldCaseSourceFamily":
        if not self.source_family.strip():
            raise ValueError("source_family must not be blank")
        if self.status in {"collected", "partial"}:
            if self.records_collected is None:
                raise ValueError(
                    "records_collected is required for collected "
                    "source families"
                )
        elif self.records_collected is not None:
            raise ValueError(
                "records_collected must remain unknown when a source family "
                "is unavailable, uncollected or not applicable"
            )
        if any(
            not _SHA256_PATTERN.fullmatch(value) for value in self.source_hashes
        ):
            raise ValueError(
                "source_hashes must contain lowercase SHA-256 values"
            )
        if len(self.source_hashes) != len(set(self.source_hashes)):
            raise ValueError("source_hashes must be unique")
        if any(not value.strip() for value in self.forms):
            raise ValueError("forms must not contain blank values")
        if len(self.forms) != len(set(self.forms)):
            raise ValueError("forms must be unique")
        if (
            self.start_date
            and self.end_date
            and self.start_date > self.end_date
        ):
            raise ValueError("source start_date must not follow end_date")
        if any(not value.strip() for value in self.source_urls):
            raise ValueError("source_urls must not contain blank values")
        if len(self.source_urls) != len(set(self.source_urls)):
            raise ValueError("source_urls must be unique")
        if any(not warning.strip() for warning in self.warnings):
            raise ValueError("source warnings must not be blank")
        return self


class GreenwaldCaseArtifactReference(BaseModel):
    """Immutable reference to an already-built valuation or review artifact."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    artifact_type: Literal[
        "normalization",
        "asset_value",
        "earnings_power",
        "franchise_value",
        "scenario",
        "margin_of_safety",
        "evidence_comparison",
        "other",
    ]
    artifact_id: str = Field(min_length=1)
    content_sha256: str
    issuer_cik: str
    information_cutoff: date
    reporting_period: str | None = None
    currency: str | None = None
    unit: str | None = None
    share_unit: str | None = None

    @model_validator(mode="after")
    def validate_artifact_reference(self) -> "GreenwaldCaseArtifactReference":
        if not self.artifact_id.strip():
            raise ValueError("artifact_id must not be blank")
        if not _SHA256_PATTERN.fullmatch(self.content_sha256):
            raise ValueError("content_sha256 must be a lowercase SHA-256 value")
        if not _CIK_PATTERN.fullmatch(self.issuer_cik):
            raise ValueError(
                "artifact issuer_cik must be a zero-padded 10-digit CIK"
            )
        for field_name in (
            "reporting_period",
            "currency",
            "unit",
            "share_unit",
        ):
            value = getattr(self, field_name)
            if value is not None and not value.strip():
                raise ValueError(f"{field_name} must not be blank")
        if self.currency is not None and not _CURRENCY_PATTERN.fullmatch(
            self.currency
        ):
            raise ValueError(
                "artifact currency must be a three-letter uppercase code"
            )
        return self


class GreenwaldCaseIssue(BaseModel):
    """An unresolved state; never a numeric substitute for missing evidence."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    issue_id: str = Field(min_length=1)
    status: Literal[
        "unknown",
        "unavailable",
        "uncollected",
        "not_applicable",
        "conflicted",
        "not_comparable",
        "requires_human_review",
    ]
    description: str = Field(min_length=1)
    source_family: str | None = None
    evidence_ids: tuple[str, ...] = ()

    @model_validator(mode="after")
    def validate_issue(self) -> "GreenwaldCaseIssue":
        if not self.issue_id.strip() or not self.description.strip():
            raise ValueError("issue_id and description must not be blank")
        if self.source_family is not None and not self.source_family.strip():
            raise ValueError("source_family must not be blank")
        if any(not value.strip() for value in self.evidence_ids):
            raise ValueError("issue evidence_ids must not contain blank values")
        if len(self.evidence_ids) != len(set(self.evidence_ids)):
            raise ValueError("issue evidence_ids must be unique")
        return self


class GreenwaldCaseMarketObservation(BaseModel):
    """A dated market observation kept separate from the valuation cutoff."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    price: Decimal
    currency: str
    observed_at: datetime
    source: _base.SourceRef
    source_sha256: str
    price_basis: Literal["raw_close", "adjusted_close"] = "raw_close"
    provider_close: Decimal | None = None
    adjusted_close: Decimal | None = None
    provider_symbol: str | None = None
    exchange: str | None = None
    exchange_timezone: str | None = None
    dividends: Decimal | None = None
    stock_splits: str | None = None
    retrieved_at: datetime | None = None

    @model_validator(mode="after")
    def validate_market_observation(self) -> "GreenwaldCaseMarketObservation":
        if not _CURRENCY_PATTERN.fullmatch(self.currency):
            raise ValueError(
                "market observation currency must be a three-letter code"
            )
        if (
            self.observed_at.tzinfo is None
            or self.observed_at.utcoffset() is None
        ):
            raise ValueError(
                "market observation timestamp must be timezone-aware"
            )
        if not _SHA256_PATTERN.fullmatch(self.source_sha256):
            raise ValueError("source_sha256 must be a lowercase SHA-256 value")
        if (
            self.provider_symbol is not None
            and not self.provider_symbol.strip()
        ):
            raise ValueError("market provider_symbol must not be blank")
        if self.exchange is not None and not self.exchange.strip():
            raise ValueError("market exchange must not be blank")
        if (
            self.exchange_timezone is not None
            and not self.exchange_timezone.strip()
        ):
            raise ValueError("market exchange_timezone must not be blank")
        for field_name in ("provider_close", "adjusted_close"):
            value = getattr(self, field_name)
            if value is not None and (not value.is_finite() or value <= 0):
                raise ValueError(
                    f"market {field_name} must be finite and positive"
                )
        if self.price_basis == "raw_close" and self.provider_close is not None:
            if self.price != self.provider_close:
                raise ValueError(
                    "market price must equal provider_close for raw_close"
                )
        if (
            self.price_basis == "adjusted_close"
            and self.adjusted_close is not None
        ):
            if self.price != self.adjusted_close:
                raise ValueError(
                    "market price must equal adjusted_close for adjusted_close basis"
                )
        if self.dividends is not None and (
            not self.dividends.is_finite() or self.dividends < 0
        ):
            raise ValueError("market dividends must be finite and non-negative")
        if self.stock_splits is not None and not self.stock_splits.strip():
            raise ValueError("market stock_splits must not be blank")
        if self.retrieved_at is not None and (
            self.retrieved_at.tzinfo is None
            or self.retrieved_at.utcoffset() is None
        ):
            raise ValueError("market retrieved_at must be timezone-aware")
        return self


class GreenwaldResearchCase(BaseModel):
    """Versioned manifest tying a reviewed issuer case to immutable evidence."""

    model_config = ConfigDict(
        extra="forbid", frozen=True, arbitrary_types_allowed=True
    )

    schema_version: Literal["1.1"] = "1.1"
    case_id: str = Field(min_length=1)
    created_at: datetime
    issuer_cik: str
    issuer_name: str = Field(min_length=1)
    information_cutoff: date
    valuation_date: date
    reporting_period: str = Field(min_length=1)
    period_type: Literal[
        "fiscal_year", "quarter", "interim", "ltm", "calendar_year", "other"
    ]
    currency: str
    monetary_unit: str = Field(min_length=1)
    share_unit: str = Field(min_length=1)
    source_snapshot_sha256: str
    source_manifest_sha256: str
    source_families: tuple[GreenwaldCaseSourceFamily, ...] = Field(min_length=1)
    evidence: tuple[greenwald.GreenwaldEvidenceReference, ...] = ()
    assumptions: tuple[greenwald.GreenwaldAnalystAssumption, ...] = ()
    external_requirements: tuple[
        greenwald.GreenwaldExternalRequirement, ...
    ] = ()
    artifacts: tuple[GreenwaldCaseArtifactReference, ...] = ()
    validation_report: greenwald_validation.GreenwaldValidationReport | None = (
        None
    )
    unresolved_items: tuple[GreenwaldCaseIssue, ...] = ()
    market_observations: tuple[GreenwaldCaseMarketObservation, ...] = ()
    warnings: tuple[str, ...] = ()

    @model_validator(mode="after")
    def validate_case_integrity(self) -> "GreenwaldResearchCase":
        if not self.case_id.strip() or not self.issuer_name.strip():
            raise ValueError("case_id and issuer_name must not be blank")
        if not _CIK_PATTERN.fullmatch(self.issuer_cik):
            raise ValueError("issuer_cik must be a zero-padded 10-digit CIK")
        if not _CURRENCY_PATTERN.fullmatch(self.currency):
            raise ValueError("currency must be a three-letter uppercase code")
        if not self.reporting_period.strip():
            raise ValueError("reporting_period must not be blank")
        if not self.monetary_unit.strip() or not self.share_unit.strip():
            raise ValueError("monetary_unit and share_unit must not be blank")
        if (
            self.created_at.tzinfo is None
            or self.created_at.utcoffset() is None
        ):
            raise ValueError("created_at must be timezone-aware")
        for field_name in ("source_snapshot_sha256", "source_manifest_sha256"):
            if not _SHA256_PATTERN.fullmatch(getattr(self, field_name)):
                raise ValueError(
                    f"{field_name} must be a lowercase SHA-256 value"
                )

        source_names = [item.source_family for item in self.source_families]
        if len(source_names) != len(set(source_names)):
            raise ValueError("source_families must be unique")
        artifact_ids = [item.artifact_id for item in self.artifacts]
        if len(artifact_ids) != len(set(artifact_ids)):
            raise ValueError("artifact_ids must be unique")
        issue_ids = [item.issue_id for item in self.unresolved_items]
        if len(issue_ids) != len(set(issue_ids)):
            raise ValueError("unresolved issue_ids must be unique")
        if any(not warning.strip() for warning in self.warnings):
            raise ValueError("case warnings must not be blank")

        for artifact in self.artifacts:
            if artifact.issuer_cik != self.issuer_cik:
                raise ValueError(
                    "artifact issuer_cik does not match case issuer"
                )
            if artifact.information_cutoff != self.information_cutoff:
                raise ValueError(
                    "artifact information_cutoff does not match case cutoff"
                )

        evidence_ids = {item.evidence_id for item in self.evidence}
        source_names_set = set(source_names)
        for requirement in self.external_requirements:
            if not set(requirement.evidence_ids).issubset(evidence_ids):
                raise ValueError(
                    "external requirement evidence IDs must be "
                    "present in case evidence"
                )
        for issue in self.unresolved_items:
            if (
                issue.source_family is not None
                and issue.source_family not in source_names_set
            ):
                raise ValueError(
                    f"unresolved issue {issue.issue_id!r} references an "
                    "unknown source family"
                )
            if not set(issue.evidence_ids).issubset(evidence_ids):
                raise ValueError(
                    f"unresolved issue {issue.issue_id!r} references "
                    "unknown evidence"
                )

        assumption_names = [item.name for item in self.assumptions]
        if len(assumption_names) != len(set(assumption_names)):
            raise ValueError("assumption names must be unique")

        for assumption in self.assumptions:
            if (
                assumption.as_of.tzinfo is None
                or assumption.as_of.utcoffset() is None
            ):
                raise ValueError(
                    "assumption as_of timestamps must be timezone-aware"
                )

        if self.validation_report is not None:
            if (
                self.validation_report.company.casefold()
                != self.issuer_name.casefold()
            ):
                raise ValueError(
                    "validation report company does not match case issuer"
                )
            report_evidence_ids = {
                evidence_id
                for criterion in self.validation_report.criteria
                for evidence_id in criterion.evidence_ids
            }
            if not report_evidence_ids.issubset(evidence_ids):
                raise ValueError(
                    "validation report evidence IDs must be "
                    "present in case evidence"
                )
            assumption_names = {item.name for item in self.assumptions}
            report_assumptions = {
                name
                for criterion in self.validation_report.criteria
                for name in criterion.assumption_names
            }
            if not report_assumptions.issubset(assumption_names):
                raise ValueError(
                    "validation report assumption names must be present "
                    "in case assumptions"
                )
        return self

    def canonical_json(self) -> str:
        """Return canonical JSON while preserving legacy observation hashes.

        Optional market-provenance fields are emitted only when they were
        present in the input model. This keeps pre-provenance case archives'
        canonical bytes and SHA-256 values stable after model evolution.
        """
        payload = self.model_dump(mode="json")
        serialized_observations = payload.get("market_observations", [])
        for observation, serialized in zip(
            self.market_observations, serialized_observations, strict=True
        ):
            for field_name in _MARKET_OBSERVATION_ADDITIVE_FIELDS:
                if field_name not in observation.model_fields_set:
                    serialized.pop(field_name, None)
        return json.dumps(
            payload,
            sort_keys=True,
            separators=(",", ":"),
            ensure_ascii=False,
            allow_nan=False,
        )

    @property
    def content_sha256(self) -> str:
        """Hash the canonical manifest bytes, excluding no provenance fields."""
        return hashlib.sha256(self.canonical_json().encode("utf-8")).hexdigest()
