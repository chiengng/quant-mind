"""SEC evidence coverage, archive completeness and refresh diagnostics.

This module describes what a set of already-collected SEC source results does
and does not cover. It performs no network requests and treats a missing
observation as a collection gap, never as proof that no filing or disclosure
exists.
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from datetime import date
from typing import Literal

from quantmind.preprocess.sec_capital_structure_risk import (
    SecCapitalStructureRiskIndex,
)
from quantmind.preprocess.sec_edgar import (
    SecFiling,
    SecFilingArchiveCollection,
    SecFinancials,
    SecSource,
)
from quantmind.preprocess.sec_filing_narratives import SecFilingNarrativeIndex
from quantmind.preprocess.sec_filing_tables import SecFilingTableIndex
from quantmind.preprocess.sec_financial_statement_notes import (
    SecDatasetRow,
    SecFinancialStatementNotesCollection,
)
from quantmind.preprocess.sec_ownership_datasets import (
    SecForm13FCollection,
    SecInsiderTransactionsCollection,
)
from quantmind.preprocess.sec_ownership_search import (
    SecOwnershipCandidateDocumentsCollection,
    SecOwnershipSearchCollection,
)
from quantmind.preprocess.sec_research_inputs import SecResearchInputIndex
from quantmind.preprocess.sec_unified_financial_evidence import (
    SecUnifiedFinancialEvidenceIndex,
)

CoverageSourceKind = Literal[
    "submissions",
    "company_facts",
    "financial_statement_notes",
    "financial_statement_notes_archives",
    "inline_xbrl",
    "native_xbrl",
    "filing_archive",
    "filing_narratives",
    "filing_tables",
    "capital_structure_risk",
    "beneficial_ownership_search",
    "beneficial_ownership_filing_documents",
    "insider_transactions",
    "form13f",
]


@dataclass(frozen=True, slots=True)
class SecEvidenceArtifactFingerprint:
    """Stable identity and content hash for one retrieved SEC source artifact."""

    source_kind: str
    source_key: str
    accession_number: str | None
    filename: str | None
    url: str
    sha256: str
    retrieved_at: str


@dataclass(frozen=True, slots=True)
class SecEvidenceSourceCoverage:
    """Observed coverage and known limitations for one SEC source family."""

    source_kind: CoverageSourceKind
    available: bool
    record_count: int
    filing_count: int
    unique_accession_count: int
    accession_numbers: tuple[str, ...]
    forms: tuple[str, ...]
    amendment_filing_count: int
    first_filing_date: str | None
    last_filing_date: str | None
    first_report_period: str | None
    last_report_period: str | None
    source_artifact_count: int
    missing_source_provenance_count: int
    warnings: tuple[str, ...]
    metrics: tuple[tuple[str, int], ...] = ()


@dataclass(frozen=True, slots=True)
class SecEvidenceCoverageReport:
    """Issuer-wide description of returned SEC evidence, scope and provenance."""

    issuer_cik: str
    issuer_name: str
    requested_forms: tuple[str, ...]
    requested_start_date: str | None
    requested_end_date: str | None
    observed_forms: tuple[str, ...]
    requested_forms_not_observed: tuple[str, ...]
    filing_accessions: tuple[str, ...]
    amendment_accessions: tuple[str, ...]
    out_of_scope_accessions: tuple[str, ...]
    sources: tuple[SecEvidenceSourceCoverage, ...]
    artifacts: tuple[SecEvidenceArtifactFingerprint, ...]
    warnings: tuple[str, ...]
    snapshot_sha256: str

    def by_source_kind(
        self, source_kind: CoverageSourceKind
    ) -> SecEvidenceSourceCoverage | None:
        """Return one source report by its exact source-family name."""
        return next(
            (item for item in self.sources if item.source_kind == source_kind),
            None,
        )


@dataclass(frozen=True, slots=True)
class SecEvidenceArtifactChange:
    """A stable source key whose content hash changed between snapshots."""

    source_key: str
    previous_sha256: str
    current_sha256: str
    previous_url: str
    current_url: str


@dataclass(frozen=True, slots=True)
class SecEvidenceRefreshDiff:
    """Compare two snapshots without treating coverage regressions as deletions."""

    issuer_cik: str
    previous_snapshot_sha256: str
    current_snapshot_sha256: str
    newly_observed_accessions: tuple[str, ...]
    no_longer_observed_accessions: tuple[str, ...]
    newly_observed_artifacts: tuple[SecEvidenceArtifactFingerprint, ...]
    no_longer_observed_artifacts: tuple[SecEvidenceArtifactFingerprint, ...]
    changed_artifacts: tuple[SecEvidenceArtifactChange, ...]
    warnings: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class _FilingObservation:
    accession: str
    form: str
    filed: str
    report_period: str | None


def _iso(value: date | str | None) -> str | None:
    return value.isoformat() if isinstance(value, date) else value


def _cik_key(value: str) -> str:
    digits = value.strip()
    if not digits.isdigit():
        raise ValueError(f"issuer CIK must contain only digits: {value!r}")
    return str(int(digits))


def _dates(values: tuple[str | None, ...]) -> tuple[str | None, str | None]:
    usable = tuple(sorted(value for value in values if value))
    return (usable[0], usable[-1]) if usable else (None, None)


def _forms(values: tuple[str, ...]) -> tuple[str, ...]:
    return tuple(
        sorted({value.strip().upper() for value in values if value.strip()})
    )


def _artifact(
    *,
    kind: str,
    key: str,
    source: SecSource,
    accession: str | None = None,
    filename: str | None = None,
) -> SecEvidenceArtifactFingerprint:
    return SecEvidenceArtifactFingerprint(
        source_kind=kind,
        source_key=key,
        accession_number=accession,
        filename=filename,
        url=source.url,
        sha256=source.sha256,
        retrieved_at=source.retrieved_at,
    )


def _unique_artifacts(
    values: list[SecEvidenceArtifactFingerprint],
) -> tuple[SecEvidenceArtifactFingerprint, ...]:
    unique: dict[str, SecEvidenceArtifactFingerprint] = {}
    for value in values:
        existing = unique.get(value.source_key)
        if existing is None or value.sha256 > existing.sha256:
            unique[value.source_key] = value
    return tuple(unique[key] for key in sorted(unique))


def _dataset_date_iso(value: str) -> str:
    """Normalize SEC DERA date strings (YYYYMMDD) to ISO for comparisons."""
    raw = value.strip()
    if len(raw) == 8 and raw.isdigit():
        try:
            return date(int(raw[:4]), int(raw[4:6]), int(raw[6:8])).isoformat()
        except ValueError:
            return raw
    return raw[:10] if len(raw) >= 10 else raw


def _dataset_row_value(row: SecDatasetRow, *names: str) -> str:
    """Return the first non-empty SEC dataset column from a preserved row."""
    for name in names:
        value = row.get(name)
        if value:
            return value
    return ""


def _source_coverage(
    *,
    kind: CoverageSourceKind,
    available: bool,
    observations: tuple[_FilingObservation, ...] = (),
    record_count: int = 0,
    artifact_count: int = 0,
    missing_provenance_count: int = 0,
    warnings: tuple[str, ...] = (),
    metrics: tuple[tuple[str, int], ...] = (),
) -> SecEvidenceSourceCoverage:
    accessions = tuple(
        sorted({item.accession for item in observations if item.accession})
    )
    filing_dates = _dates(tuple(item.filed for item in observations))
    report_periods = _dates(tuple(item.report_period for item in observations))
    forms = _forms(tuple(item.form for item in observations))
    return SecEvidenceSourceCoverage(
        source_kind=kind,
        available=available,
        record_count=record_count,
        filing_count=len(accessions),
        unique_accession_count=len(accessions),
        accession_numbers=accessions,
        forms=forms,
        amendment_filing_count=len(
            {
                item.accession
                for item in observations
                if item.accession and item.form.upper().endswith("/A")
            }
        ),
        first_filing_date=filing_dates[0],
        last_filing_date=filing_dates[1],
        first_report_period=report_periods[0],
        last_report_period=report_periods[1],
        source_artifact_count=artifact_count,
        missing_source_provenance_count=missing_provenance_count,
        warnings=tuple(dict.fromkeys(warnings)),
        metrics=metrics,
    )


def _observations_from_filings(
    filings: tuple[SecFiling, ...],
) -> tuple[_FilingObservation, ...]:
    return tuple(
        _FilingObservation(
            accession=item.accession_number,
            form=item.form,
            filed=item.filing_date.isoformat(),
            report_period=_iso(item.report_date),
        )
        for item in filings
    )


def _snapshot_hash(
    issuer_cik: str,
    accessions: tuple[str, ...],
    artifacts: tuple[SecEvidenceArtifactFingerprint, ...],
    sources: tuple[SecEvidenceSourceCoverage, ...],
    requested_forms: tuple[str, ...],
    start_date: str | None,
    end_date: str | None,
) -> str:
    payload = {
        "issuer_cik": issuer_cik,
        "accessions": accessions,
        "artifacts": [
            (
                item.source_key,
                item.url,
                item.sha256,
                item.retrieved_at,
            )
            for item in artifacts
        ],
        "sources": [
            (
                item.source_kind,
                item.available,
                item.record_count,
                item.filing_count,
                item.source_artifact_count,
                item.missing_source_provenance_count,
                item.metrics,
            )
            for item in sources
        ],
        "requested_forms": requested_forms,
        "start_date": start_date,
        "end_date": end_date,
    }
    encoded = json.dumps(
        payload, sort_keys=True, separators=(",", ":")
    ).encode()
    return hashlib.sha256(encoded).hexdigest()


def index_sec_evidence_coverage(
    *,
    financials: SecFinancials | None = None,
    financial_statement_notes: SecFinancialStatementNotesCollection
    | None = None,
    financial_statement_notes_index: SecResearchInputIndex | None = None,
    financial_evidence: SecUnifiedFinancialEvidenceIndex | None = None,
    filing_archive: SecFilingArchiveCollection | None = None,
    filing_narratives: SecFilingNarrativeIndex | None = None,
    filing_tables: SecFilingTableIndex | None = None,
    capital_structure_risk: SecCapitalStructureRiskIndex | None = None,
    ownership_search: SecOwnershipSearchCollection | None = None,
    ownership_documents: SecOwnershipCandidateDocumentsCollection | None = None,
    insider_transactions: SecInsiderTransactionsCollection | None = None,
    form13f: SecForm13FCollection | None = None,
    requested_forms: tuple[str, ...] = (),
    start_date: date | None = None,
    end_date: date | None = None,
) -> SecEvidenceCoverageReport:
    """Describe the observed coverage of one or more already-collected SEC inputs.

    Scope filters are supplied explicitly because collection result types do
    not retain every caller configuration. Unobserved requested forms are
    reported as gaps in this selected result set, not as evidence that no
    such SEC filing exists. Archive artifact limits, missing extraction,
    missing source provenance and parser warnings remain visible.
    """
    if (
        start_date is not None
        and end_date is not None
        and start_date > end_date
    ):
        raise ValueError("start_date must be on or before end_date")

    issuer_candidates: list[tuple[str, str]] = []
    if financials is not None:
        issuer_candidates.append(
            (financials.issuer.cik, financials.issuer.name)
        )
    if financial_statement_notes is not None:
        issuer_candidates.append(
            (
                financial_statement_notes.issuer.cik,
                financial_statement_notes.issuer.name,
            )
        )
    if financial_statement_notes_index is not None:
        issuer_candidates.append(
            (
                financial_statement_notes_index.issuer_cik,
                financial_statement_notes_index.issuer_name,
            )
        )
    if financial_evidence is not None:
        issuer_candidates.append(
            (financial_evidence.issuer_cik, financial_evidence.issuer_name)
        )
    if filing_archive is not None:
        issuer_candidates.append(
            (filing_archive.issuer.cik, filing_archive.issuer.name)
        )
    if filing_narratives is not None:
        issuer_candidates.append(
            (filing_narratives.issuer_cik, filing_narratives.issuer_name)
        )
    if filing_tables is not None:
        issuer_candidates.append(
            (filing_tables.issuer_cik, filing_tables.issuer_name)
        )
    if capital_structure_risk is not None:
        issuer_candidates.append(
            (
                capital_structure_risk.issuer_cik,
                capital_structure_risk.issuer_name,
            )
        )
    if ownership_documents is not None:
        issuer_candidates.append(
            (ownership_documents.issuer.cik, ownership_documents.issuer.name)
        )
    if insider_transactions is not None:
        issuer_candidates.append(
            (insider_transactions.issuer.cik, insider_transactions.issuer.name)
        )
    if not issuer_candidates:
        raise ValueError(
            "at least one SEC evidence collection must be provided"
        )

    issuer_cik, issuer_name = issuer_candidates[0]
    expected_cik = _cik_key(issuer_cik)
    for candidate_cik, candidate_name in issuer_candidates[1:]:
        if _cik_key(candidate_cik) != expected_cik:
            raise ValueError(
                "SEC evidence sources must refer to the same issuer CIK; "
                f"received {issuer_cik!r} ({issuer_name}) and "
                f"{candidate_cik!r} ({candidate_name})"
            )

    source_reports: list[SecEvidenceSourceCoverage] = []
    artifacts: list[SecEvidenceArtifactFingerprint] = []
    all_observations: list[_FilingObservation] = []
    warnings: list[str] = []

    if financials is not None:
        financial_observations = _observations_from_filings(financials.filings)
        all_observations.extend(financial_observations)
        warnings.extend(financials.warnings)
        submission_sources = tuple(
            source
            for source in financials.sources
            if "submissions" in source.url.casefold()
        )
        fact_sources = tuple(
            source
            for source in financials.sources
            if "companyfacts" in source.url.casefold()
        )
        for source in submission_sources:
            artifacts.append(
                _artifact(
                    kind="submissions",
                    key=f"submissions:{source.url}",
                    source=source,
                )
            )
        for source in fact_sources:
            artifacts.append(
                _artifact(
                    kind="company_facts",
                    key=f"company_facts:{source.url}",
                    source=source,
                )
            )
        other_sources = tuple(
            source
            for source in financials.sources
            if source not in (*submission_sources, *fact_sources)
        )
        for index, source in enumerate(other_sources):
            artifacts.append(
                _artifact(
                    kind="sec_api_response",
                    key=f"sec_api_response:{source.url}:{index}",
                    source=source,
                )
            )
        source_reports.append(
            _source_coverage(
                kind="submissions",
                available=True,
                observations=financial_observations,
                record_count=len(financials.filings),
                artifact_count=len(submission_sources),
                warnings=financials.warnings,
            )
        )
        source_reports.append(
            _source_coverage(
                kind="company_facts",
                available=True,
                observations=tuple(
                    _FilingObservation(
                        accession=fact.accession_number or "",
                        form=fact.form or "",
                        filed=_iso(fact.filed) or "",
                        report_period=_iso(fact.end),
                    )
                    for fact in financials.facts
                ),
                record_count=len(financials.facts),
                artifact_count=len(fact_sources),
                missing_provenance_count=(
                    1 if financials.facts and not fact_sources else 0
                ),
                warnings=financials.warnings,
            )
        )

    if financial_statement_notes is not None:
        notes_observations: list[_FilingObservation] = []
        dataset_rows = 0
        accession_counts = 0
        truncated_tables = 0
        missing_tables = 0
        notes_warnings = list(financial_statement_notes.warnings)
        for dataset in financial_statement_notes.datasets:
            accession_counts += dataset.accession_count
            notes_warnings.extend(dataset.warnings)
            sub = dataset.table("sub")
            if sub is not None:
                dataset_rows += len(sub.rows)
                for row in sub.rows:
                    accession = row.get("adsh") or ""
                    form = row.get("form") or ""
                    filed = _dataset_date_iso(row.get("filed") or "")
                    period = _dataset_date_iso(row.get("period") or "")
                    if accession:
                        notes_observations.append(
                            _FilingObservation(
                                accession=accession,
                                form=form,
                                filed=filed,
                                report_period=period or None,
                            )
                        )
            for table in dataset.tables:
                if table.truncated:
                    truncated_tables += 1
            if sub is None:
                missing_tables += 1
            artifacts.append(
                _artifact(
                    kind="financial_statement_notes",
                    key=f"financial_statement_notes:{dataset.source.url}",
                    source=dataset.source,
                )
            )
        for index, source in enumerate(
            financial_statement_notes.discovery_sources
        ):
            artifacts.append(
                _artifact(
                    kind="sec_api_response",
                    key=f"financial_statement_notes_index:{source.url}:{index}",
                    source=source,
                    filename="financial-statement-notes-data-sets",
                )
            )
        all_observations.extend(notes_observations)
        warnings.extend(notes_warnings)
        source_reports.append(
            _source_coverage(
                kind="financial_statement_notes_archives",
                available=True,
                observations=tuple(notes_observations),
                record_count=sum(
                    len(table.rows)
                    for dataset in financial_statement_notes.datasets
                    for table in dataset.tables
                ),
                artifact_count=len(financial_statement_notes.datasets),
                warnings=tuple(notes_warnings),
                metrics=(
                    ("dataset_count", len(financial_statement_notes.datasets)),
                    ("dataset_accession_count_sum", accession_counts),
                    ("sub_table_row_count", dataset_rows),
                    ("truncated_table_count", truncated_tables),
                    ("missing_sub_table_count", missing_tables),
                ),
            )
        )

    if financial_statement_notes_index is not None:
        notes_index_observations = tuple(
            _FilingObservation(
                accession=item.accession_number or "",
                form=item.form or "",
                filed=item.filing_date or "",
                report_period=item.report_period or None,
            )
            for item in financial_statement_notes_index.facts
        )
        all_observations.extend(notes_index_observations)
        warnings.extend(financial_statement_notes_index.warnings)
        source_fingerprints: list[SecEvidenceArtifactFingerprint] = []
        missing = 0
        for item in financial_statement_notes_index.facts:
            if item.source_url and item.source_sha256:
                source_fingerprints.append(
                    SecEvidenceArtifactFingerprint(
                        source_kind="financial_statement_notes_record",
                        source_key=f"financial_statement_notes_record:{item.source_url}",
                        accession_number=item.accession_number or None,
                        filename=item.table_name,
                        url=item.source_url,
                        sha256=item.source_sha256,
                        retrieved_at=item.source_retrieved_at,
                    )
                )
            else:
                missing += 1
        artifacts.extend(source_fingerprints)
        source_reports.append(
            _source_coverage(
                kind="financial_statement_notes",
                available=True,
                observations=notes_index_observations,
                record_count=len(financial_statement_notes_index.facts),
                artifact_count=len(source_fingerprints),
                missing_provenance_count=missing,
                warnings=financial_statement_notes_index.warnings,
            )
        )

    if financial_evidence is not None:
        warnings.extend(financial_evidence.warnings)
        for kind in (
            "company_facts",
            "financial_statement_notes",
            "inline_xbrl",
            "native_xbrl",
        ):
            if kind == "company_facts" and financials is not None:
                continue
            if kind == "financial_statement_notes" and (
                financial_statement_notes is not None
                or financial_statement_notes_index is not None
            ):
                continue
            records = financial_evidence.by_source_kind(kind)
            financial_source_observations = tuple(
                _FilingObservation(
                    accession=item.accession_number or "",
                    form=item.form or "",
                    filed=item.filing_date or "",
                    report_period=item.report_date
                    or item.period_end
                    or item.period_instant,
                )
                for item in records
            )
            all_observations.extend(financial_source_observations)
            for item in records:
                if item.source is None:
                    continue
                artifacts.append(
                    _artifact(
                        kind=kind,
                        key=(
                            f"{kind}:{item.accession_number or 'no-accession'}:"
                            f"{item.source_filename or ''}:{item.source.url}"
                        ),
                        source=item.source,
                        accession=item.accession_number,
                        filename=item.source_filename,
                    )
                )
            source_reports.append(
                _source_coverage(
                    kind=kind,
                    available=True,
                    observations=financial_source_observations,
                    record_count=len(records),
                    artifact_count=len(
                        {
                            (item.source.url, item.source.sha256)
                            for item in records
                            if item.source is not None
                        }
                    ),
                    missing_provenance_count=sum(
                        item.source is None for item in records
                    ),
                )
            )

    if filing_archive is not None:
        archive_observations = tuple(
            _FilingObservation(
                accession=archive.filing.accession_number,
                form=archive.filing.form,
                filed=archive.filing.filing_date.isoformat(),
                report_period=_iso(archive.filing.report_date),
            )
            for archive in filing_archive.documents
        )
        all_observations.extend(archive_observations)
        warnings.extend(filing_archive.warnings)
        archive_warnings: list[str] = list(filing_archive.warnings)
        listed = selected = failed = missing_source = missing_content = (
            missing_primary
        ) = 0
        for archive in filing_archive.documents:
            archive_warnings.extend(archive.warnings)
            listed += archive.listed_file_count
            selected += len(archive.artifacts)
            primary_seen = False
            for artifact in archive.artifacts:
                primary_seen = primary_seen or artifact.is_primary
                if artifact.error:
                    failed += 1
                if artifact.source is None:
                    missing_source += 1
                if (
                    not artifact.content
                    and artifact.raw_content is None
                    and not artifact.error
                ):
                    missing_content += 1
                if artifact.source is not None:
                    artifacts.append(
                        _artifact(
                            kind="filing_archive_artifact",
                            key=(
                                f"filing_archive_artifact:"
                                f"{artifact.filing.accession_number}:"
                                f"{artifact.filename}:{artifact.source.url}"
                            ),
                            source=artifact.source,
                            accession=artifact.filing.accession_number,
                            filename=artifact.filename,
                        )
                    )
            if not primary_seen:
                missing_primary += 1
            artifacts.append(
                _artifact(
                    kind="filing_archive_manifest",
                    key=f"filing_archive_manifest:{archive.manifest_source.url}",
                    source=archive.manifest_source,
                    accession=archive.filing.accession_number,
                    filename="index.json",
                )
            )
        warnings.extend(archive_warnings)
        source_reports.append(
            _source_coverage(
                kind="filing_archive",
                available=True,
                observations=archive_observations,
                record_count=selected,
                artifact_count=sum(
                    archive.listed_file_count >= 0
                    for archive in filing_archive.documents
                ),
                missing_provenance_count=missing_source,
                warnings=tuple(archive_warnings),
                metrics=(
                    ("archive_filing_count", len(filing_archive.documents)),
                    ("manifest_listed_file_count", listed),
                    ("selected_artifact_count", selected),
                    (
                        "unselected_manifest_file_count",
                        max(0, listed - selected),
                    ),
                    ("artifact_error_count", failed),
                    ("artifact_missing_source_count", missing_source),
                    ("artifact_missing_text_or_raw_count", missing_content),
                    ("archive_missing_primary_artifact_count", missing_primary),
                ),
            )
        )

    if filing_narratives is not None:
        narrative_observations = tuple(
            _FilingObservation(
                accession=section.accession_number,
                form=section.form,
                filed=section.filing_date.isoformat(),
                report_period=_iso(section.report_date),
            )
            for section in filing_narratives.sections
        )
        all_observations.extend(narrative_observations)
        warnings.extend(filing_narratives.warnings)
        source_reports.append(
            _source_coverage(
                kind="filing_narratives",
                available=True,
                observations=narrative_observations,
                record_count=len(filing_narratives.sections),
                artifact_count=len(
                    {
                        (section.source_url, section.source_sha256)
                        for section in filing_narratives.sections
                    }
                ),
                warnings=filing_narratives.warnings,
                metrics=(
                    (
                        "source_document_count",
                        filing_narratives.source_document_count,
                    ),
                    (
                        "unclassified_section_count",
                        filing_narratives.unclassified_section_count,
                    ),
                ),
            )
        )
        for section in filing_narratives.sections:
            source = SecSource(
                url=section.source_url,
                sha256=section.source_sha256,
                retrieved_at=section.source_retrieved_at,
            )
            artifacts.append(
                _artifact(
                    kind="filing_narrative",
                    key=(
                        f"filing_narrative:{section.accession_number}:"
                        f"{section.filename}:{section.source_url}"
                    ),
                    source=source,
                    accession=section.accession_number,
                    filename=section.filename,
                )
            )

    if filing_tables is not None:
        table_observations = tuple(
            _FilingObservation(
                accession=item.accession_number,
                form=item.form,
                filed=item.filing_date,
                report_period=item.report_date,
            )
            for item in filing_tables.tables
        )
        all_observations.extend(table_observations)
        warnings.extend(filing_tables.warnings)
        warnings.extend(
            f"Filing table {item.table_id} is truncated."
            for item in filing_tables.tables
            if item.truncated
        )
        source_reports.append(
            _source_coverage(
                kind="filing_tables",
                available=True,
                observations=table_observations,
                record_count=len(filing_tables.tables)
                + len(filing_tables.footnotes),
                artifact_count=sum(
                    item.source_url is not None for item in filing_tables.tables
                )
                + sum(
                    item.source_url is not None
                    for item in filing_tables.footnotes
                ),
                missing_provenance_count=sum(
                    item.source_url is None for item in filing_tables.tables
                )
                + sum(
                    item.source_url is None for item in filing_tables.footnotes
                ),
                warnings=filing_tables.warnings,
                metrics=(
                    ("table_count", len(filing_tables.tables)),
                    ("footnote_count", len(filing_tables.footnotes)),
                    (
                        "truncated_table_count",
                        sum(item.truncated for item in filing_tables.tables),
                    ),
                ),
            )
        )
        for item in (*filing_tables.tables, *filing_tables.footnotes):
            if item.source_url and item.source_sha256:
                source = SecSource(
                    url=item.source_url,
                    sha256=item.source_sha256,
                    retrieved_at=item.source_retrieved_at or "",
                )
                artifacts.append(
                    _artifact(
                        kind="filing_table_or_footnote",
                        key=(
                            f"filing_table_or_footnote:{item.accession_number}:"
                            f"{item.filename}:{item.source_url}"
                        ),
                        source=source,
                        accession=item.accession_number,
                        filename=item.filename,
                    )
                )

    if capital_structure_risk is not None:
        risk_observations = tuple(
            _FilingObservation(
                accession=item.accession_number,
                form=item.form,
                filed=item.filing_date,
                report_period=item.report_date,
            )
            for item in capital_structure_risk.leads
            if item.accession_number and item.form and item.filing_date
        )
        all_observations.extend(risk_observations)
        warnings.extend(capital_structure_risk.warnings)
        source_reports.append(
            _source_coverage(
                kind="capital_structure_risk",
                available=True,
                observations=risk_observations,
                record_count=len(capital_structure_risk.leads),
                artifact_count=sum(
                    item.source_url is not None
                    for item in capital_structure_risk.leads
                ),
                missing_provenance_count=sum(
                    item.source_url is None
                    for item in capital_structure_risk.leads
                ),
                warnings=capital_structure_risk.warnings,
                metrics=(
                    ("lead_count", capital_structure_risk.lead_count),
                    (
                        "risk_category_count",
                        sum(
                            count > 0
                            for _, count in capital_structure_risk.category_counts
                        ),
                    ),
                ),
            )
        )
        for item in capital_structure_risk.leads:
            if item.source_url and item.source_sha256:
                source = SecSource(
                    url=item.source_url,
                    sha256=item.source_sha256,
                    retrieved_at=item.source_retrieved_at or "",
                )
                artifacts.append(
                    _artifact(
                        kind="capital_structure_risk",
                        key=(
                            f"capital_structure_risk:{item.accession_number}:"
                            f"{item.source_filename}:{item.source_url}"
                        ),
                        source=source,
                        accession=item.accession_number,
                        filename=item.source_filename,
                    )
                )

    if ownership_search is not None:
        ownership_search_observations = tuple(
            _FilingObservation(
                accession=item.accession_number,
                form=item.form,
                filed=item.filing_date.isoformat(),
                report_period=_iso(item.report_date),
            )
            for item in ownership_search.hits
        )
        all_observations.extend(ownership_search_observations)
        warnings.extend(ownership_search.warnings)
        pages = ownership_search.pages
        for index, page in enumerate(pages):
            artifacts.append(
                _artifact(
                    kind="beneficial_ownership_search",
                    key=(
                        f"beneficial_ownership_search:{page.query}:"
                        f"{page.offset}:{page.source.url}:{index}"
                    ),
                    source=page.source,
                )
            )
        source_reports.append(
            _source_coverage(
                kind="beneficial_ownership_search",
                available=True,
                observations=ownership_search_observations,
                record_count=len(ownership_search.hits),
                artifact_count=len(pages),
                warnings=ownership_search.warnings,
                metrics=(
                    ("query_count", len(ownership_search.queries)),
                    ("page_count", len(pages)),
                    ("document_hit_count", len(ownership_search.hits)),
                    (
                        "reported_first_page_total_sum",
                        sum(page.total for page in pages if page.offset == 0),
                    ),
                ),
            )
        )
    else:
        source_reports.append(
            _source_coverage(
                kind="beneficial_ownership_search",
                available=False,
                warnings=(
                    "No cross-filer Schedule 13D/G search collection was supplied.",
                ),
            )
        )

    if ownership_documents is not None:
        document_observations = tuple(
            _FilingObservation(
                accession=item.filing.accession_number,
                form=item.filing.form,
                filed=item.filing.filing_date.isoformat(),
                report_period=(
                    item.filing.report_date.isoformat()
                    if item.filing.report_date is not None
                    else None
                ),
            )
            for item in ownership_documents.documents
        )
        warnings.extend(ownership_documents.warnings)
        ownership_archive_warnings = list(ownership_documents.warnings)
        artifact_count = 0
        submission_metadata_source_count = 0
        primary_document_count = 0
        matched_document_count = 0
        archive_count = 0
        listed_file_count = 0
        selected_artifact_count = 0
        artifact_error_count = 0
        artifact_missing_source_count = 0
        artifact_missing_content_count = 0
        archive_downloaded_bytes = 0
        indexed_source_identities: set[tuple[str, str]] = set()
        seen_accession_archives: set[tuple[str, str]] = set()
        for item in ownership_documents.documents:
            hit = item.search_hit
            for index, source in enumerate(item.submission_sources):
                identity = (source.url, source.sha256)
                if identity in indexed_source_identities:
                    continue
                indexed_source_identities.add(identity)
                artifacts.append(
                    _artifact(
                        kind="beneficial_ownership_submission_metadata",
                        key=(
                            f"beneficial_ownership_submission_metadata:"
                            f"{hit.filer_cik}:{source.url}:{index}"
                        ),
                        source=source,
                        accession=hit.accession_number,
                        filename="submissions.json",
                    )
                )
                submission_metadata_source_count += 1
                artifact_count += 1

        for item in ownership_documents.documents:
            hit = item.search_hit
            primary_document = item.primary_document
            if primary_document is not None:
                source = primary_document.source
                identity = (source.url, source.sha256)
                if identity not in indexed_source_identities:
                    indexed_source_identities.add(identity)
                    artifacts.append(
                        _artifact(
                            kind="beneficial_ownership_primary_filing_document",
                            key=(
                                f"beneficial_ownership_primary_filing_document:"
                                f"{hit.accession_number}:"
                                f"{item.filing.primary_document}:{source.url}"
                            ),
                            source=source,
                            accession=hit.accession_number,
                            filename=item.filing.primary_document,
                        )
                    )
                    primary_document_count += 1
                    artifact_count += 1

        for item in ownership_documents.documents:
            hit = item.search_hit
            matched_document = item.matched_document
            if matched_document is not None:
                source = matched_document.source
                identity = (source.url, source.sha256)
                if identity not in indexed_source_identities:
                    indexed_source_identities.add(identity)
                    artifacts.append(
                        _artifact(
                            kind="beneficial_ownership_search_hit_document",
                            key=(
                                f"beneficial_ownership_search_hit_document:"
                                f"{hit.accession_number}:{hit.filename}:{source.url}"
                            ),
                            source=source,
                            accession=hit.accession_number,
                            filename=hit.filename,
                        )
                    )
                    matched_document_count += 1
                    artifact_count += 1

        for item in ownership_documents.documents:
            hit = item.search_hit
            archive = item.archive
            if archive is None:
                continue
            accession_key = (hit.filer_cik, hit.accession_number)
            if accession_key in seen_accession_archives:
                continue
            seen_accession_archives.add(accession_key)
            archive_count += 1
            listed_file_count += archive.listed_file_count
            selected_artifact_count += len(archive.artifacts)
            archive_downloaded_bytes += archive.downloaded_bytes
            ownership_archive_warnings.extend(archive.warnings)
            warnings.extend(
                f"{hit.accession_number}: {warning}"
                for warning in archive.warnings
            )
            manifest_identity = (
                archive.manifest_source.url,
                archive.manifest_source.sha256,
            )
            if manifest_identity not in indexed_source_identities:
                indexed_source_identities.add(manifest_identity)
                artifacts.append(
                    _artifact(
                        kind="beneficial_ownership_filing_archive_manifest",
                        key=(
                            f"beneficial_ownership_filing_archive_manifest:"
                            f"{hit.accession_number}:{archive.manifest_source.url}"
                        ),
                        source=archive.manifest_source,
                        accession=hit.accession_number,
                        filename="index.json",
                    )
                )
                artifact_count += 1
            for archive_artifact in archive.artifacts:
                source = archive_artifact.source
                if source is not None:
                    identity = (source.url, source.sha256)
                    if identity in indexed_source_identities:
                        continue
                if (
                    archive_artifact.error
                    or archive_artifact.extraction_status
                    in {
                        "download_failed",
                        "extraction_failed",
                        "skipped_per_file_limit",
                        "skipped_total_byte_limit",
                    }
                ):
                    artifact_error_count += 1
                if source is None:
                    artifact_missing_source_count += 1
                    continue
                if (
                    not archive_artifact.content.strip()
                    and archive_artifact.raw_content is None
                ):
                    artifact_missing_content_count += 1
                indexed_source_identities.add((source.url, source.sha256))
                artifacts.append(
                    _artifact(
                        kind="beneficial_ownership_filing_archive_artifact",
                        key=(
                            f"beneficial_ownership_filing_archive_artifact:"
                            f"{hit.accession_number}:{archive_artifact.filename}:"
                            f"{source.url}"
                        ),
                        source=source,
                        accession=hit.accession_number,
                        filename=archive_artifact.filename,
                    )
                )
                artifact_count += 1
        all_observations.extend(document_observations)
        resolved_accessions = {
            (item.search_hit.filer_cik, item.filing.accession_number)
            for item in ownership_documents.documents
            if item.primary_document_resolved
        }
        source_reports.append(
            _source_coverage(
                kind="beneficial_ownership_filing_documents",
                available=True,
                observations=document_observations,
                record_count=len(ownership_documents.documents),
                artifact_count=artifact_count,
                warnings=tuple(dict.fromkeys(ownership_archive_warnings)),
                metrics=(
                    (
                        "candidate_filing_count",
                        len(ownership_documents.documents),
                    ),
                    (
                        "primary_document_metadata_resolved_count",
                        len(resolved_accessions),
                    ),
                    (
                        "downloaded_primary_document_count",
                        primary_document_count,
                    ),
                    (
                        "downloaded_search_hit_document_count",
                        matched_document_count,
                    ),
                    (
                        "submission_metadata_source_count",
                        submission_metadata_source_count,
                    ),
                    ("archive_count", archive_count),
                    ("manifest_listed_file_count", listed_file_count),
                    (
                        "selected_archive_artifact_count",
                        selected_artifact_count,
                    ),
                    ("artifact_error_count", artifact_error_count),
                    (
                        "artifact_missing_source_count",
                        artifact_missing_source_count,
                    ),
                    (
                        "artifact_missing_content_count",
                        artifact_missing_content_count,
                    ),
                    ("archive_downloaded_bytes", archive_downloaded_bytes),
                ),
            )
        )
    else:
        source_reports.append(
            _source_coverage(
                kind="beneficial_ownership_filing_documents",
                available=False,
                warnings=(
                    "No original Schedule 13D/G search-hit filing documents were acquired.",
                ),
            )
        )

    if insider_transactions is not None:
        insider_observations_list: list[_FilingObservation] = []
        table_row_count = 0
        truncated_table_count = 0
        missing_submission_table_count = 0
        insider_warnings = list(insider_transactions.warnings)
        for dataset in insider_transactions.datasets:
            insider_warnings.extend(dataset.warnings)
            table_row_count += sum(len(table.rows) for table in dataset.tables)
            truncated_table_count += sum(
                table.truncated for table in dataset.tables
            )
            submission = dataset.table("submission")
            if submission is None:
                missing_submission_table_count += 1
            else:
                for row in submission.rows:
                    accession = _dataset_row_value(
                        row, "accession_number", "adsh"
                    )
                    if accession:
                        insider_observations_list.append(
                            _FilingObservation(
                                accession=accession,
                                form=_dataset_row_value(
                                    row, "document_type", "form"
                                ),
                                filed=_dataset_date_iso(
                                    _dataset_row_value(
                                        row, "filing_date", "filed"
                                    )
                                ),
                                report_period=(
                                    _dataset_date_iso(
                                        _dataset_row_value(
                                            row, "period_of_report", "period"
                                        )
                                    )
                                    or None
                                ),
                            )
                        )
            artifacts.append(
                _artifact(
                    kind="insider_transactions",
                    key=f"insider_transactions:{dataset.source.url}",
                    source=dataset.source,
                )
            )
        for index, source in enumerate(insider_transactions.discovery_sources):
            artifacts.append(
                _artifact(
                    kind="sec_api_response",
                    key=f"insider_transactions_index:{source.url}:{index}",
                    source=source,
                    filename="insider-transactions-data-sets",
                )
            )
        insider_observations = tuple(insider_observations_list)
        all_observations.extend(insider_observations)
        warnings.extend(insider_warnings)
        source_reports.append(
            _source_coverage(
                kind="insider_transactions",
                available=True,
                observations=insider_observations,
                record_count=table_row_count,
                artifact_count=len(insider_transactions.datasets),
                warnings=tuple(insider_warnings),
                metrics=(
                    ("dataset_count", len(insider_transactions.datasets)),
                    ("submission_count", len(insider_observations)),
                    ("table_row_count", table_row_count),
                    ("truncated_table_count", truncated_table_count),
                    (
                        "missing_submission_table_count",
                        missing_submission_table_count,
                    ),
                ),
            )
        )
    else:
        source_reports.append(
            _source_coverage(
                kind="insider_transactions",
                available=False,
                warnings=(
                    "No issuer-CIK-filtered Form 3/4/5 dataset collection was supplied.",
                ),
            )
        )

    if form13f is not None:
        form13f_observations_list: list[_FilingObservation] = []
        table_row_count = 0
        holding_row_count = 0
        truncated_table_count = 0
        missing_submission_table_count = 0
        form13f_warnings = list(form13f.warnings)
        for dataset in form13f.datasets:
            form13f_warnings.extend(dataset.warnings)
            table_row_count += sum(len(table.rows) for table in dataset.tables)
            truncated_table_count += sum(
                table.truncated for table in dataset.tables
            )
            submission = dataset.table("submission")
            if submission is None:
                missing_submission_table_count += 1
            else:
                for row in submission.rows:
                    accession = _dataset_row_value(
                        row, "accession_number", "adsh"
                    )
                    if accession:
                        form13f_observations_list.append(
                            _FilingObservation(
                                accession=accession,
                                form=_dataset_row_value(
                                    row, "submissiontype", "form"
                                ),
                                filed=_dataset_date_iso(
                                    _dataset_row_value(
                                        row, "filing_date", "filed"
                                    )
                                ),
                                report_period=(
                                    _dataset_date_iso(
                                        _dataset_row_value(
                                            row,
                                            "period_of_report",
                                            "periodofreport",
                                        )
                                    )
                                    or None
                                ),
                            )
                        )
            infotable = dataset.table("infotable")
            holding_row_count += (
                len(infotable.rows) if infotable is not None else 0
            )
            artifacts.append(
                _artifact(
                    kind="form13f",
                    key=f"form13f:{dataset.source.url}",
                    source=dataset.source,
                )
            )
        for index, source in enumerate(form13f.discovery_sources):
            artifacts.append(
                _artifact(
                    kind="sec_api_response",
                    key=f"form13f_index:{source.url}:{index}",
                    source=source,
                    filename="form-13f-data-sets",
                )
            )
        form13f_observations = tuple(form13f_observations_list)
        all_observations.extend(form13f_observations)
        warnings.extend(form13f_warnings)
        source_reports.append(
            _source_coverage(
                kind="form13f",
                available=True,
                observations=form13f_observations,
                record_count=table_row_count,
                artifact_count=len(form13f.datasets),
                warnings=tuple(form13f_warnings),
                metrics=(
                    ("dataset_count", len(form13f.datasets)),
                    ("submission_count", len(form13f_observations)),
                    ("table_row_count", table_row_count),
                    ("holding_row_count", holding_row_count),
                    ("requested_cusip_count", len(form13f.cusips)),
                    ("truncated_table_count", truncated_table_count),
                    (
                        "missing_submission_table_count",
                        missing_submission_table_count,
                    ),
                ),
            )
        )
    else:
        source_reports.append(
            _source_coverage(
                kind="form13f",
                available=False,
                warnings=(
                    "No CUSIP-filtered Form 13F dataset collection was supplied.",
                ),
            )
        )

    all_observations = [item for item in all_observations if item.accession]
    filing_accessions = tuple(
        sorted({item.accession for item in all_observations})
    )
    observed_forms = _forms(tuple(item.form for item in all_observations))
    requested = _forms(requested_forms)
    not_observed = tuple(
        form for form in requested if form not in observed_forms
    )
    amendments = tuple(
        sorted(
            {
                item.accession
                for item in all_observations
                if item.form.upper().endswith("/A")
            }
        )
    )
    out_of_scope = tuple(
        sorted(
            {
                item.accession
                for item in all_observations
                if (
                    (
                        start_date is not None
                        and item.filed
                        and item.filed < start_date.isoformat()
                    )
                    or (
                        end_date is not None
                        and item.filed
                        and item.filed > end_date.isoformat()
                    )
                )
            }
        )
    )

    if not_observed:
        warnings.append(
            "Requested forms were not observed in the supplied collections: "
            + ", ".join(not_observed)
            + ". This is a gap in the selected evidence set, not proof that no SEC filings exist."
        )
    if out_of_scope:
        warnings.append(
            "Some returned filings fall outside the explicitly requested filing-date scope."
        )
    if not artifacts:
        warnings.append(
            "No source fingerprints were available; refresh comparisons will be limited."
        )

    source_reports.sort(key=lambda item: item.source_kind)
    artifact_snapshot = _unique_artifacts(artifacts)
    warnings_tuple = tuple(dict.fromkeys(warnings))
    start_iso = start_date.isoformat() if start_date else None
    end_iso = end_date.isoformat() if end_date else None
    snapshot_sha = _snapshot_hash(
        issuer_cik.zfill(10),
        filing_accessions,
        artifact_snapshot,
        tuple(source_reports),
        requested,
        start_iso,
        end_iso,
    )
    return SecEvidenceCoverageReport(
        issuer_cik=issuer_cik.zfill(10),
        issuer_name=issuer_name,
        requested_forms=requested,
        requested_start_date=start_iso,
        requested_end_date=end_iso,
        observed_forms=observed_forms,
        requested_forms_not_observed=not_observed,
        filing_accessions=filing_accessions,
        amendment_accessions=amendments,
        out_of_scope_accessions=out_of_scope,
        sources=tuple(source_reports),
        artifacts=artifact_snapshot,
        warnings=warnings_tuple,
        snapshot_sha256=snapshot_sha,
    )


def compare_sec_evidence_coverage(
    previous: SecEvidenceCoverageReport,
    current: SecEvidenceCoverageReport,
) -> SecEvidenceRefreshDiff:
    """Compare two immutable coverage snapshots for an issuer.

    Accessions/artifacts missing in the current snapshot are reported as
    no-longer-observed, which may indicate a changed query scope or source
    collection bound. The function never interprets them as deleted filings.
    """
    if _cik_key(previous.issuer_cik) != _cik_key(current.issuer_cik):
        raise ValueError("coverage snapshots must refer to the same issuer CIK")

    previous_accessions = set(previous.filing_accessions)
    current_accessions = set(current.filing_accessions)
    previous_artifacts = {item.source_key: item for item in previous.artifacts}
    current_artifacts = {item.source_key: item for item in current.artifacts}

    new_artifacts = tuple(
        current_artifacts[key]
        for key in sorted(current_artifacts.keys() - previous_artifacts.keys())
    )
    missing_artifacts = tuple(
        previous_artifacts[key]
        for key in sorted(previous_artifacts.keys() - current_artifacts.keys())
    )
    changed = tuple(
        SecEvidenceArtifactChange(
            source_key=key,
            previous_sha256=previous_artifacts[key].sha256,
            current_sha256=current_artifacts[key].sha256,
            previous_url=previous_artifacts[key].url,
            current_url=current_artifacts[key].url,
        )
        for key in sorted(previous_artifacts.keys() & current_artifacts.keys())
        if previous_artifacts[key].sha256 != current_artifacts[key].sha256
    )

    return SecEvidenceRefreshDiff(
        issuer_cik=current.issuer_cik,
        previous_snapshot_sha256=previous.snapshot_sha256,
        current_snapshot_sha256=current.snapshot_sha256,
        newly_observed_accessions=tuple(
            sorted(current_accessions - previous_accessions)
        ),
        no_longer_observed_accessions=tuple(
            sorted(previous_accessions - current_accessions)
        ),
        newly_observed_artifacts=new_artifacts,
        no_longer_observed_artifacts=missing_artifacts,
        changed_artifacts=changed,
        warnings=(
            "No-longer-observed accessions and artifacts may reflect changed date/form "
            "filters or collection limits; they must not be interpreted as deleted "
            "or withdrawn SEC filings.",
        )
        if missing_artifacts or previous_accessions - current_accessions
        else (),
    )


__all__ = [
    "CoverageSourceKind",
    "SecEvidenceArtifactChange",
    "SecEvidenceArtifactFingerprint",
    "SecEvidenceCoverageReport",
    "SecEvidenceRefreshDiff",
    "SecEvidenceSourceCoverage",
    "compare_sec_evidence_coverage",
    "index_sec_evidence_coverage",
]
