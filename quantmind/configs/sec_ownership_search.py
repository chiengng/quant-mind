"""Configuration for cross-filer SEC beneficial-ownership discovery."""

from datetime import date

from pydantic import Field, field_validator

from quantmind.configs.sec_edgar import SecFinancialsCfg


class SecBeneficialOwnershipSearchCfg(SecFinancialsCfg):
    """Bounded EDGAR full-text search for Schedule 13D/G filings.

    Search terms should include issuer name and useful security identifiers.
    Do not set the inherited CIK filter: EFTS applies that filter to filers,
    which would exclude the third-party reporting persons this flow seeks.
    """

    forms: tuple[str, ...] = ("SC 13D", "SC 13D/A", "SC 13G", "SC 13G/A")
    query_terms: tuple[str, ...] = Field(min_length=1)
    start_date: date | None = None
    end_date: date | None = None
    max_pages_per_query: int = Field(default=10, ge=1, le=100)
    max_hits: int = Field(default=1_000, ge=1, le=10_000)
    max_candidate_documents: int = Field(default=100, ge=1, le=1_000)
    max_candidate_document_bytes: int = Field(
        default=30_000_000, gt=0, le=100_000_000
    )

    @field_validator("query_terms")
    @classmethod
    def validate_query_terms(cls, value: tuple[str, ...]) -> tuple[str, ...]:
        """Require distinct, non-empty search terms."""
        cleaned = tuple(term.strip() for term in value)
        if any(not term for term in cleaned):
            raise ValueError("query_terms must not contain blank terms")
        if len(set(cleaned)) != len(cleaned):
            raise ValueError("query_terms must not contain duplicates")
        return cleaned

    @field_validator("forms")
    @classmethod
    def validate_ownership_forms(
        cls, value: tuple[str, ...]
    ) -> tuple[str, ...]:
        """Limit this discovery flow to beneficial-ownership schedules."""
        allowed = {"SC 13D", "SC 13D/A", "SC 13G", "SC 13G/A"}
        if not value or any(form not in allowed for form in value):
            raise ValueError("forms must contain only SC 13D/G and amendments")
        return value
