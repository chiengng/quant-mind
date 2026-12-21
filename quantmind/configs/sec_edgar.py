"""Configuration for public SEC EDGAR collection."""

import re
from datetime import date
from email.utils import parseaddr
from urllib.parse import urlsplit

from pydantic import Field, ValidationInfo, field_validator

from quantmind.configs.base import BaseFlowCfg


class SecFinancialsCfg(BaseFlowCfg):
    """Controls deterministic collection from the free SEC JSON APIs."""

    user_agent: str = Field(
        min_length=8,
        description="Application name and monitored contact email",
    )
    timeout_seconds: float = Field(default=30.0, gt=0, le=120)
    max_response_bytes: int = Field(default=100_000_000, gt=0)
    min_request_interval_seconds: float = Field(default=0.12, ge=0.1)
    forms: tuple[str, ...] = ("10-K", "10-Q", "10-K/A", "10-Q/A")
    start_date: date | None = None
    end_date: date | None = None

    @field_validator("user_agent")
    @classmethod
    def validate_contact(cls, value: str) -> str:
        """Require an identifiable application and contact email."""
        _, address = parseaddr(value)
        if not re.fullmatch(r"[^\s@]+@[^\s@]+\.[^\s@]+", address):
            address = value.strip().rsplit(maxsplit=1)[-1].strip("<>")
        if not re.fullmatch(r"[^\s@]+@[^\s@]+\.[^\s@]+", address):
            raise ValueError("user_agent must include a contact email address")
        return value

    @field_validator("forms")
    @classmethod
    def validate_forms(cls, value: tuple[str, ...]) -> tuple[str, ...]:
        """Restrict collection to recognized SEC forms used by research flows."""
        allowed = {
            "10-K",
            "10-K/A",
            "10-Q",
            "10-Q/A",
            "20-F",
            "20-F/A",
            "40-F",
            "40-F/A",
            "S-1",
            "S-1/A",
            "S-3",
            "S-3/A",
            "S-3ASR",
            "S-4",
            "S-4/A",
            "S-8",
            "S-8/A",
            "S-11",
            "S-11/A",
            "F-1",
            "F-1/A",
            "F-3",
            "F-3/A",
            "F-3ASR",
            "F-4",
            "F-4/A",
            "424B1",
            "424B2",
            "424B3",
            "424B4",
            "424B5",
            "424B7",
            "424B8",
            "FWP",
            "144",
            "144/A",
            "8-A",
            "8-A/A",
            "8-A12B",
            "8-A12G",
            "10-12B",
            "10-12B/A",
            "10-12G",
            "10-12G/A",
            "11-K",
            "11-K/A",
            "8-K",
            "8-K/A",
            "6-K",
            "6-K/A",
            "DEF 14A",
            "DEFA14A",
            "DEFR14A",
            "PRE 14A",
            "PREC14A",
            "PRER14A",
            "3",
            "3/A",
            "4",
            "4/A",
            "5",
            "5/A",
            "SC 13D",
            "SC 13D/A",
            "SC 13G",
            "SC 13G/A",
            "13F-HR",
            "13F-HR/A",
            "13F-NT",
            "13F-NT/A",
            "SC TO-T",
            "SC TO-T/A",
            "SC TO-I",
            "SC TO-I/A",
            "SC 14D9",
            "SC 14D9/A",
            "SC 13E3",
            "SC 13E3/A",
            "SC 14F1",
            "SC 14F1/A",
            "DEFM14A",
            "DEFM14C",
            "DEFC14A",
            "DEFC14C",
            "PREM14A",
            "PREM14C",
            "PREC14C",
            "PRER14C",
        }
        if not value or any(form not in allowed for form in value):
            raise ValueError("forms must contain recognized SEC form types")
        return value

    @field_validator("end_date")
    @classmethod
    def date_range_requires_valid_start(
        cls, value: date | None, info: ValidationInfo
    ) -> date | None:
        """Reject an end date earlier than the configured start date."""
        start = info.data.get("start_date")
        if value is not None and start is not None and value < start:
            raise ValueError("end_date must be on or after start_date")
        return value


def _validate_sec_dataset_zip_urls(
    value: tuple[str, ...], *, path_prefix: str, dataset_name: str
) -> tuple[str, ...]:
    """Accept only explicit HTTPS ZIPs from one official SEC data-set path."""
    if not value or len(set(value)) != len(value):
        raise ValueError(
            "dataset_urls must be non-empty and contain no duplicates"
        )
    for url in value:
        try:
            parsed = urlsplit(url)
            port = parsed.port
        except ValueError as exc:
            raise ValueError("dataset_urls contains an invalid URL") from exc
        if (
            parsed.scheme != "https"
            or parsed.hostname not in {"www.sec.gov", "sec.gov"}
            or port not in (None, 443)
            or parsed.username is not None
            or parsed.password is not None
            or not re.fullmatch(
                re.escape(path_prefix) + r"[A-Za-z0-9_-]+\.zip",
                parsed.path,
                flags=re.IGNORECASE,
            )
            or parsed.query
            or parsed.fragment
        ):
            raise ValueError(
                f"dataset_urls must point to official SEC {dataset_name} ZIP archives"
            )
    return value


class SecFinancialStatementNotesCfg(SecFinancialsCfg):
    """Bounds ingestion of SEC Financial Statement and Notes ZIP datasets."""

    dataset_urls: tuple[str, ...] = ()
    max_period_archives: int = Field(default=48, ge=1, le=240)
    max_dataset_bytes: int = Field(default=800_000_000, gt=0, le=1_000_000_000)
    max_dataset_entries: int = Field(default=32, ge=1, le=128)
    max_dataset_uncompressed_bytes: int = Field(
        default=5_000_000_000, gt=0, le=10_000_000_000
    )
    max_rows_per_table: int = Field(default=250_000, ge=1, le=1_000_000)

    @field_validator("dataset_urls")
    @classmethod
    def validate_dataset_urls(cls, value: tuple[str, ...]) -> tuple[str, ...]:
        """Accept only explicit SEC-hosted Financial Statement and Notes ZIPs."""
        return _validate_sec_dataset_zip_urls(
            value,
            path_prefix="/files/dera/data/financial-statement-notes-data-sets/",
            dataset_name="Financial Statement and Notes",
        )


class SecInsiderTransactionsCfg(SecFinancialsCfg):
    """Bounds ingestion of quarterly SEC Forms 3/4/5 transaction ZIPs."""

    forms: tuple[str, ...] = ("3", "3/A", "4", "4/A", "5", "5/A")
    dataset_urls: tuple[str, ...] = ()
    max_period_archives: int = Field(default=48, ge=1, le=240)
    max_dataset_bytes: int = Field(default=50_000_000, gt=0, le=100_000_000)
    max_dataset_entries: int = Field(default=32, ge=1, le=128)
    max_dataset_uncompressed_bytes: int = Field(
        default=2_000_000_000, gt=0, le=5_000_000_000
    )
    max_rows_per_table: int = Field(default=500_000, ge=1, le=2_000_000)

    @field_validator("dataset_urls")
    @classmethod
    def validate_dataset_urls(cls, value: tuple[str, ...]) -> tuple[str, ...]:
        """Accept only official SEC Insider Transactions ZIP archives."""
        return _validate_sec_dataset_zip_urls(
            value,
            path_prefix=(
                "/files/datastandardsinnovation/data/"
                "insider-transactions-data-sets/"
            ),
            dataset_name="Insider Transactions",
        )


class SecForm13FCfg(SecFinancialsCfg):
    """Bounds ingestion of quarterly SEC institutional Form 13F ZIPs."""

    forms: tuple[str, ...] = ("13F-HR", "13F-HR/A")
    dataset_urls: tuple[str, ...] = ()
    max_period_archives: int = Field(default=48, ge=1, le=240)
    max_dataset_bytes: int = Field(default=250_000_000, gt=0, le=500_000_000)
    max_dataset_entries: int = Field(default=32, ge=1, le=128)
    max_dataset_uncompressed_bytes: int = Field(
        default=8_000_000_000, gt=0, le=10_000_000_000
    )
    max_rows_per_table: int = Field(default=500_000, ge=1, le=2_000_000)

    @field_validator("dataset_urls")
    @classmethod
    def validate_dataset_urls(cls, value: tuple[str, ...]) -> tuple[str, ...]:
        """Accept only official SEC Form 13F ZIP archives."""
        return _validate_sec_dataset_zip_urls(
            value,
            path_prefix=(
                "/files/datastandardsinnovation/data/form-13f-data-sets/"
            ),
            dataset_name="Form 13F",
        )


class SecFilingDocumentsCfg(SecFinancialsCfg):
    """Bounds primary filing-document retrieval for one issuer."""

    max_documents: int = Field(default=3, ge=1, le=25)
    max_document_bytes: int = Field(default=30_000_000, gt=0, le=100_000_000)


class SecInlineXbrlCfg(SecFilingDocumentsCfg):
    """Bounds Inline XBRL extraction from primary SEC filing documents."""

    max_documents: int = Field(default=1, ge=1, le=10)


class SecTaxonomyCfg(SecInlineXbrlCfg):
    """Bounds taxonomy schemas and linkbases retrieved for a filing."""

    max_taxonomy_documents: int = Field(default=50, ge=1, le=100)
    max_taxonomy_document_bytes: int = Field(
        default=15_000_000, gt=0, le=25_000_000
    )
    max_taxonomy_total_bytes: int = Field(
        default=100_000_000, gt=0, le=150_000_000
    )


class SecFilingArchiveCfg(SecFinancialsCfg):
    """Bounds full accession-folder inventory and artifact extraction."""

    max_documents: int = Field(default=1, ge=1, le=10)
    max_artifacts: int = Field(default=250, ge=1, le=500)
    max_manifest_entries: int = Field(default=5_000, ge=1, le=10_000)
    max_artifact_bytes: int = Field(default=30_000_000, gt=0, le=100_000_000)
    max_total_artifact_bytes: int = Field(
        default=200_000_000, gt=0, le=500_000_000
    )
    max_archive_entries: int = Field(default=2_000, ge=1, le=5_000)
    max_archive_uncompressed_bytes: int = Field(
        default=150_000_000, gt=0, le=500_000_000
    )
    retain_raw_content: bool = True


class SecXbrlInstanceCfg(SecFilingArchiveCfg):
    """Bounds extraction of native XBRL instance XML from filing archives."""

    max_instance_documents: int = Field(default=100, ge=1, le=1_000)
