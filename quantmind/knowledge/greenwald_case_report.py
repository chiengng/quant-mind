"""Deterministic Markdown rendering for provenance-preserving Greenwald bundles."""

from __future__ import annotations

import json
from datetime import date, datetime
from typing import Any

from quantmind.knowledge.greenwald_case_bundle import GreenwaldCaseBundleArchive


def _cell(value: Any) -> str:
    """Format one Markdown table cell without inventing missing values."""
    if value is None:
        return "unknown"
    if isinstance(value, (date, datetime)):
        return value.isoformat()
    if isinstance(value, (tuple, list)):
        return ", ".join(_cell(item) for item in value) or "—"
    if isinstance(value, dict):
        return json.dumps(
            value,
            sort_keys=True,
            separators=(",", ":"),
            ensure_ascii=False,
        )
    return str(value).replace("|", r"\|").replace("\n", " ")


def _table(headers: tuple[str, ...], rows: list[tuple[Any, ...]]) -> list[str]:
    """Build a stable Markdown table from caller-ordered rows."""
    lines = [
        "| " + " | ".join(headers) + " |",
        "| " + " | ".join("---" for _ in headers) + " |",
    ]
    lines.extend(
        "| " + " | ".join(_cell(value) for value in row) + " |" for row in rows
    )
    return lines


def _pretty_json(value: Any) -> str:
    return json.dumps(
        value,
        sort_keys=True,
        indent=2,
        ensure_ascii=False,
    )


def render_greenwald_case_report(archive: GreenwaldCaseBundleArchive) -> str:
    """Render supplied case data as deterministic Markdown; perform no analysis."""
    case = archive.case
    fence = chr(96) * 3
    lines = [
        f"# Greenwald research case: {case.issuer_name}",
        "",
        f"- Case ID: `{case.case_id}`",
        f"- Issuer CIK: `{case.issuer_cik}`",
        f"- Information cutoff: {case.information_cutoff.isoformat()}",
        f"- Valuation date: {case.valuation_date.isoformat()}",
        f"- Reporting period: {case.reporting_period} ({case.period_type})",
        f"- Currency: {case.currency}",
        f"- Monetary unit: {case.monetary_unit}",
        f"- Share unit: {case.share_unit}",
        f"- Manifest SHA-256: `{case.content_sha256}`",
        f"- Source snapshot SHA-256: `{case.source_snapshot_sha256}`",
        f"- Source manifest SHA-256: `{case.source_manifest_sha256}`",
        f"- Bundle format: `{archive.bundle_format_version}`",
        "",
        "> This report reproduces supplied evidence, assumptions, validation states "
        "and typed artifacts. It performs no calculations, issuer selection or "
        "accounting judgments.",
        "",
        "## Source collection scope",
        "",
    ]
    source_rows = [
        (
            item.source_family,
            item.status,
            item.records_collected,
            item.forms,
            (
                f"{item.start_date.isoformat() if item.start_date else 'unknown'}"
                f" to {item.end_date.isoformat() if item.end_date else 'unknown'}"
            ),
            item.record_limit,
            item.source_hashes,
            item.source_urls,
            item.auto_discovered,
        )
        for item in case.source_families
    ]
    lines.extend(
        _table(
            (
                "Source family",
                "Collection state",
                "Records",
                "Forms",
                "Date range",
                "Limit",
                "Source hashes",
                "Source URLs",
                "Auto-discovered",
            ),
            source_rows,
        )
    )

    lines.extend(["", "## Evidence register", ""])
    evidence_rows = [
        (item.evidence_id, item.relationship, item.interpretation)
        for item in case.evidence
    ]
    if evidence_rows:
        lines.extend(
            _table(
                ("Evidence ID", "Relationship", "Interpretation"), evidence_rows
            )
        )
    else:
        lines.append("No evidence references supplied.")

    lines.extend(["", "## Analyst assumptions", ""])
    assumption_rows = [
        (
            item.name,
            item.value,
            item.unit,
            item.rationale,
            item.as_of,
            item.source.kind,
            item.source.uri,
        )
        for item in case.assumptions
    ]
    if assumption_rows:
        lines.extend(
            _table(
                (
                    "Assumption",
                    "Value",
                    "Unit",
                    "Rationale",
                    "As of",
                    "Source kind",
                    "Source URI",
                ),
                assumption_rows,
            )
        )
    else:
        lines.append("No analyst assumptions supplied.")

    lines.extend(["", "## External research requirements", ""])
    requirement_rows = [
        (item.description, item.status, item.reason, item.evidence_ids)
        for item in case.external_requirements
    ]
    if requirement_rows:
        lines.extend(
            _table(
                ("Requirement", "State", "Reason", "Evidence IDs"),
                requirement_rows,
            )
        )
    else:
        lines.append("No external research requirements recorded.")

    lines.extend(["", "## Cross-artifact validation", ""])
    if case.validation_report is None:
        lines.append("No validation report supplied.")
    elif not case.validation_report.criteria:
        lines.append("Validation report contains no criterion entries.")
    else:
        validation_rows = [
            (
                item.criterion,
                item.status,
                item.readiness_status,
                item.evidence_ids,
                item.assumption_names,
                item.unresolved_comparison_ids,
                item.external_research_required,
                item.limitations,
            )
            for item in case.validation_report.criteria
        ]
        lines.extend(
            _table(
                (
                    "Criterion",
                    "Validation state",
                    "Readiness state",
                    "Evidence IDs",
                    "Assumptions",
                    "Unresolved comparisons",
                    "External research required",
                    "Limitations",
                ),
                validation_rows,
            )
        )

    lines.extend(["", "## Unresolved items", ""])
    issue_rows = [
        (
            item.issue_id,
            item.status,
            item.description,
            item.source_family,
            item.evidence_ids,
        )
        for item in case.unresolved_items
    ]
    if issue_rows:
        lines.extend(
            _table(
                (
                    "Issue ID",
                    "State",
                    "Description",
                    "Source family",
                    "Evidence IDs",
                ),
                issue_rows,
            )
        )
    else:
        lines.append("No unresolved items recorded.")

    lines.extend(["", "## Market observations", ""])
    market_rows = [
        (
            item.observed_at,
            item.price,
            item.currency,
            item.price_basis,
            item.provider_close,
            item.adjusted_close,
            item.provider_symbol,
            item.exchange,
            item.exchange_timezone,
            item.dividends,
            item.stock_splits,
            item.retrieved_at,
            item.source.uri,
            item.source_sha256,
        )
        for item in case.market_observations
    ]
    if market_rows:
        lines.extend(
            _table(
                (
                    "Observed at",
                    "Price",
                    "Currency",
                    "Price basis",
                    "Provider close",
                    "Adjusted close",
                    "Provider symbol",
                    "Exchange",
                    "Exchange timezone",
                    "Dividends",
                    "Stock splits",
                    "Retrieved at",
                    "Source URI",
                    "Source SHA-256",
                ),
                market_rows,
            )
        )
    else:
        lines.append("No market observations supplied.")

    lines.extend(["", "## Typed calculation and review artifacts", ""])
    if archive.artifacts:
        references_by_id = {
            reference.artifact_id: reference for reference in case.artifacts
        }
        for artifact in archive.artifacts:
            reference = references_by_id[artifact.artifact_id]
            payload = artifact.model_payload()
            payload_data = payload.model_dump(mode="json")
            evidence_ids = set(getattr(payload, "evidence_ids", ()))
            for evidence in getattr(payload, "evidence", ()):
                evidence_id = getattr(evidence, "evidence_id", None)
                if evidence_id is not None:
                    evidence_ids.add(evidence_id)
            for field_name in (
                "left_evidence_id",
                "right_evidence_id",
                "market_price_evidence_id",
            ):
                value = getattr(payload, field_name, None)
                if value is not None:
                    evidence_ids.add(value)
            evidence_ids.update(getattr(payload, "valuation_evidence_ids", ()))
            assumption_names = set(getattr(payload, "assumption_names", ()))
            assumption_names.update(
                assumption.name
                for assumption in getattr(payload, "assumptions", ())
            )
            lines.extend(
                [
                    f"### {artifact.artifact_type}: {artifact.artifact_id}",
                    "",
                    f"- Content SHA-256: `{artifact.content_sha256}`",
                    f"- Information cutoff: {_cell(reference.information_cutoff)}",
                    f"- Reporting period: {_cell(reference.reporting_period)}",
                    f"- Currency: {_cell(reference.currency)}",
                    f"- Unit: {_cell(reference.unit)}",
                    f"- Share unit: {_cell(reference.share_unit)}",
                    f"- Evidence IDs: {_cell(tuple(sorted(evidence_ids)))}",
                    f"- Assumption names: {_cell(tuple(sorted(assumption_names)))}",
                    "",
                    fence + "json",
                    _pretty_json(payload_data),
                    fence,
                    "",
                ]
            )
    else:
        lines.append("No typed calculation/review payloads embedded.")

    external_artifacts = [
        item for item in case.artifacts if item.artifact_type == "other"
    ]
    lines.extend(["", "## External artifact references", ""])
    if external_artifacts:
        external_rows = [
            (
                item.artifact_id,
                item.artifact_type,
                item.content_sha256,
                item.information_cutoff,
                item.reporting_period,
                item.currency,
                item.unit,
                item.share_unit,
            )
            for item in external_artifacts
        ]
        lines.extend(
            _table(
                (
                    "Artifact ID",
                    "Type",
                    "SHA-256",
                    "Information cutoff",
                    "Period",
                    "Currency",
                    "Unit",
                    "Share unit",
                ),
                external_rows,
            )
        )
    else:
        lines.append("No external artifact-only references recorded.")

    lines.extend(["", "## Warnings", ""])
    warnings = (
        *case.warnings,
        *(
            warning
            for source in case.source_families
            for warning in source.warnings
        ),
    )
    lines.extend(f"- {warning}" for warning in warnings)
    if not warnings:
        lines.append("No warnings recorded.")

    lines.extend(["", "---", ""])
    lines.append(
        "Unknown counts remain unknown; a collected count of zero remains "
        "explicitly zero. "
        "Conflicted and not-comparable states are preserved as supplied."
    )
    return "\n".join(lines).rstrip() + "\n"
