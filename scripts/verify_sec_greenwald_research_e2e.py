"""Bounded live E2E for the unified Greenwald SEC research orchestration."""

import asyncio
import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile
from datetime import date, datetime, timezone
from pathlib import Path

from quantmind.configs.sec_edgar import (
    SecFilingArchiveCfg,
    SecFinancialsCfg,
    SecFinancialStatementNotesCfg,
    SecInlineXbrlCfg,
    SecInsiderTransactionsCfg,
    SecTaxonomyCfg,
    SecXbrlInstanceCfg,
)
from quantmind.configs.sec_ownership_search import (
    SecBeneficialOwnershipSearchCfg,
)
from quantmind.flows import collect_sec_greenwald_research
from quantmind.flows.sec_greenwald_research import SecGreenwaldResearchBundle
from quantmind.flows.greenwald_case_assembly import (
    assemble_greenwald_research_case,
)
from quantmind.knowledge import GreenwaldCaseSourceFamily
from quantmind.knowledge.greenwald_case_bundle import (
    export_greenwald_case_bundle,
)


def _assert_source_hashes(name: str, sources: tuple[object, ...]) -> int:
    """Require provenance hashes for every source record actually returned."""
    for source in sources:
        url = getattr(source, "url", None)
        sha256 = getattr(source, "sha256", None)
        if url and not re.fullmatch(r"[0-9a-f]{64}", str(sha256 or "")):
            raise AssertionError(
                f"{name} source is missing a valid SHA-256: {url}"
            )
    return len(sources)


def _verify_case_report(
    bundle: SecGreenwaldResearchBundle, *, start_date: date, end_date: date
) -> None:
    """Exercise live SEC bundle -> case assembly -> archive -> report CLI."""
    source_groups = (
        ("company_facts_and_submissions", bundle.financials.sources),
        ("financial_statement_notes", bundle.financial_statement_notes.sources),
        ("filing_archive", bundle.filing_archive.sources),
        ("inline_xbrl", bundle.inline_xbrl.sources),
        ("native_xbrl", bundle.native_xbrl.sources),
        ("taxonomy", bundle.taxonomy.sources),
        ("beneficial_ownership_search", bundle.ownership_search.sources),
        (
            "beneficial_ownership_filing_documents",
            bundle.ownership_documents.sources,
        ),
        ("insider_transactions", bundle.insider_transactions.sources),
    )
    hashes_by_url = {
        source.url: source.sha256
        for _, sources in source_groups
        for source in sources
        if source.url
        and re.fullmatch(r"[0-9a-f]{64}", str(source.sha256 or ""))
    }
    source_family_states = tuple(
        GreenwaldCaseSourceFamily(
            source_family=scope.source_family,
            status="collected",
            records_collected=scope.records_collected,
            source_hashes=tuple(
                sorted(
                    {
                        hashes_by_url[url]
                        for url in scope.source_urls
                        if url in hashes_by_url
                    }
                )
            ),
        )
        for scope in bundle.source_scopes
    )
    source_manifest = {
        "source_scopes": [
            {
                "source_family": scope.source_family,
                "forms": list(scope.forms),
                "start_date": (
                    scope.start_date.isoformat() if scope.start_date else None
                ),
                "end_date": scope.end_date.isoformat()
                if scope.end_date
                else None,
                "record_limit": scope.record_limit,
                "records_collected": scope.records_collected,
                "source_urls": list(scope.source_urls),
                "auto_discovered": scope.auto_discovered,
            }
            for scope in bundle.source_scopes
        ],
        "source_hashes": sorted(set(hashes_by_url.values())),
    }
    source_manifest_sha256 = hashlib.sha256(
        json.dumps(
            source_manifest,
            sort_keys=True,
            separators=(",", ":"),
            ensure_ascii=False,
            allow_nan=False,
        ).encode("utf-8")
    ).hexdigest()
    snapshot_sha256 = bundle.coverage_report.snapshot_sha256
    if not re.fullmatch(r"[0-9a-f]{64}", snapshot_sha256):
        raise AssertionError("SEC coverage snapshot is not a valid SHA-256")

    # AAPL is only the existing public SEC smoke fixture. The generated case
    # is ephemeral and deliberately contains no selected evidence, assumptions
    # or valuation artifacts; the dates describe the bounded collection test.
    case = assemble_greenwald_research_case(
        bundle,
        case_id=f"aapl-sec-smoke-{end_date.isoformat()}",
        created_at=datetime.now(timezone.utc),
        valuation_date=end_date,
        information_cutoff=end_date,
        reporting_period=(
            f"SEC collection smoke window {start_date.isoformat()} "
            f"through {end_date.isoformat()}"
        ),
        period_type="other",
        currency="USD",
        monetary_unit="USD (smoke test only)",
        share_unit="shares (smoke test only)",
        source_snapshot_sha256=snapshot_sha256,
        source_manifest_sha256=source_manifest_sha256,
        source_family_states=source_family_states,
        additional_warnings=(
            "Smoke-test artifact only; no valuation inputs, evidence selections, "
            "analyst assumptions or investment conclusions were created.",
        ),
    )

    with tempfile.TemporaryDirectory(
        prefix="quantmind-greenwald-e2e-"
    ) as directory:
        archive_path = Path(directory) / "case.json"
        report_path = Path(directory) / "case.md"
        export_greenwald_case_bundle(case, archive_path)
        subprocess.run(
            [
                sys.executable,
                str(
                    Path(__file__).with_name("render_greenwald_case_report.py")
                ),
                "--input",
                str(archive_path),
                "--output",
                str(report_path),
                "--expected-case-sha256",
                case.content_sha256,
            ],
            check=True,
        )
        report = report_path.read_text(encoding="utf-8")

    if bundle.issuer.name not in report:
        raise AssertionError("Rendered case report lost the live SEC issuer")
    if "Smoke-test artifact only" not in report:
        raise AssertionError("Rendered report lost the smoke-test limitation")
    if "No evidence references supplied." not in report:
        raise AssertionError(
            "Smoke report unexpectedly contains selected evidence"
        )
    if "No analyst assumptions supplied." not in report:
        raise AssertionError(
            "Smoke report unexpectedly contains analyst assumptions"
        )
    for scope in bundle.source_scopes:
        if scope.source_family not in report:
            raise AssertionError(
                f"Rendered report omitted source family {scope.source_family!r}"
            )
        for url in scope.source_urls:
            if url not in report:
                raise AssertionError(
                    f"Rendered report omitted source URL {url!r}"
                )

    print(
        "PASS: live SEC collection -> case assembly -> hash-verified bundle "
        "export -> deterministic report CLI; no valuation inputs or "
        "accounting judgments were generated"
    )


async def main() -> int:
    """Run a bounded, sequential SEC collection for the existing AAPL smoke fixture."""
    user_agent = os.environ.get("SEC_USER_AGENT")
    if not user_agent:
        print(
            "ERROR: SEC_USER_AGENT is required; configure it as a GitHub "
            "Actions secret or set it in the local environment.",
            file=sys.stderr,
        )
        return 2

    # AAPL is the repository's existing SEC smoke-test fixture, not a valuation
    # input. This run creates no normalized earnings, asset marks or assumptions.
    issuer = "AAPL"
    start_date = date(2025, 1, 1)
    end_date = date.today()
    forms = ("10-K", "10-Q")
    interval = 0.12

    financials_cfg = SecFinancialsCfg(
        user_agent=user_agent,
        forms=forms,
        start_date=start_date,
        end_date=end_date,
        min_request_interval_seconds=interval,
    )
    notes_cfg = SecFinancialStatementNotesCfg(
        user_agent=user_agent,
        start_date=start_date,
        end_date=end_date,
        max_period_archives=1,
        min_request_interval_seconds=interval,
    )
    archive_cfg = SecFilingArchiveCfg(
        user_agent=user_agent,
        forms=forms,
        start_date=start_date,
        end_date=end_date,
        max_documents=1,
        max_artifacts=25,
        max_manifest_entries=1_000,
        max_artifact_bytes=10_000_000,
        max_total_artifact_bytes=25_000_000,
        max_archive_entries=1_000,
        max_archive_uncompressed_bytes=50_000_000,
        min_request_interval_seconds=interval,
    )
    inline_cfg = SecInlineXbrlCfg(
        user_agent=user_agent,
        forms=forms,
        start_date=start_date,
        end_date=end_date,
        max_documents=1,
        min_request_interval_seconds=interval,
    )
    native_cfg = SecXbrlInstanceCfg(
        user_agent=user_agent,
        forms=forms,
        start_date=start_date,
        end_date=end_date,
        max_documents=1,
        max_instance_documents=1,
        max_artifacts=25,
        min_request_interval_seconds=interval,
    )
    taxonomy_cfg = SecTaxonomyCfg(
        user_agent=user_agent,
        forms=forms,
        start_date=start_date,
        end_date=end_date,
        max_documents=1,
        max_taxonomy_documents=25,
        max_taxonomy_total_bytes=50_000_000,
        min_request_interval_seconds=interval,
    )
    ownership_cfg = SecBeneficialOwnershipSearchCfg(
        user_agent=user_agent,
        query_terms=(issuer,),
        start_date=start_date,
        end_date=end_date,
        max_pages_per_query=1,
        max_hits=25,
        max_candidate_documents=1,
        min_request_interval_seconds=interval,
    )
    insider_cfg = SecInsiderTransactionsCfg(
        user_agent=user_agent,
        start_date=start_date,
        end_date=end_date,
        max_period_archives=1,
        min_request_interval_seconds=interval,
    )

    # Do not parallelize these SEC calls: collect_sec_greenwald_research owns
    # the sequential acquisition and shared SEC request pacing.
    bundle = await collect_sec_greenwald_research(
        issuer,
        financials_cfg=financials_cfg,
        financial_statement_notes_cfg=notes_cfg,
        filing_archive_cfg=archive_cfg,
        inline_xbrl_cfg=inline_cfg,
        xbrl_instance_cfg=native_cfg,
        taxonomy_cfg=taxonomy_cfg,
        ownership_search_cfg=ownership_cfg,
        insider_transactions_cfg=insider_cfg,
        coverage_forms=forms,
        coverage_start_date=start_date,
        coverage_end_date=end_date,
    )

    cik = bundle.issuer.cik.zfill(10)
    if bundle.financials.issuer.cik.zfill(10) != cik:
        raise AssertionError(
            "Company Facts issuer does not match bundle issuer"
        )
    if bundle.dossier.issuer_cik.zfill(10) != cik:
        raise AssertionError(
            "Greenwald dossier issuer does not match bundle issuer"
        )
    if bundle.readiness.issuer_cik.zfill(10) != cik:
        raise AssertionError(
            "Readiness report issuer does not match bundle issuer"
        )
    if bundle.review_bundle.issuer_cik != cik:
        raise AssertionError(
            "Review bundle issuer does not match bundle issuer"
        )
    if bundle.coverage_report.issuer_cik.zfill(10) != cik:
        raise AssertionError(
            "Coverage report issuer does not match bundle issuer"
        )

    expected_families = {
        "company_facts_and_submissions",
        "financial_statement_notes",
        "filing_archive",
        "inline_xbrl",
        "native_xbrl",
        "taxonomy",
        "beneficial_ownership_search",
        "beneficial_ownership_filing_documents",
        "insider_transactions",
    }
    observed_families = {scope.source_family for scope in bundle.source_scopes}
    missing_families = expected_families - observed_families
    if missing_families:
        raise AssertionError(
            f"Research bundle is missing source-scope records: {sorted(missing_families)}"
        )
    for scope in bundle.source_scopes:
        if scope.records_collected < 0:
            raise AssertionError(
                f"{scope.source_family} has a negative collection count"
            )
        if (
            scope.record_limit is not None
            and scope.records_collected > scope.record_limit
        ):
            raise AssertionError(
                f"{scope.source_family} exceeded its configured record limit"
            )

    if not re.fullmatch(
        r"[0-9a-f]{64}", bundle.coverage_report.snapshot_sha256
    ):
        raise AssertionError("Coverage snapshot is missing a valid SHA-256")
    if bundle.dossier.coverage_report is None:
        raise AssertionError("Dossier does not retain its coverage report")
    if bundle.dossier.coverage_report.snapshot_sha256 != (
        bundle.coverage_report.snapshot_sha256
    ):
        raise AssertionError(
            "Dossier and coverage snapshot hashes do not match"
        )
    if bundle.readiness.coverage_snapshot_sha256 != (
        bundle.coverage_report.snapshot_sha256
    ):
        raise AssertionError(
            "Readiness and coverage snapshot hashes do not match"
        )
    if bundle.review_bundle.readiness != bundle.readiness:
        raise AssertionError(
            "Review bundle does not retain the final readiness report"
        )

    source_groups = (
        ("company facts", bundle.financials.sources),
        ("financial statement notes", bundle.financial_statement_notes.sources),
        ("filing archive", bundle.filing_archive.sources),
        ("Inline XBRL", bundle.inline_xbrl.sources),
        ("native XBRL", bundle.native_xbrl.sources),
        ("taxonomy", bundle.taxonomy.sources),
        ("ownership search", bundle.ownership_search.sources),
        ("ownership documents", bundle.ownership_documents.sources),
        ("insider transactions", bundle.insider_transactions.sources),
    )
    source_count = sum(
        _assert_source_hashes(name, sources) for name, sources in source_groups
    )

    print(
        f"PASS: unified Greenwald SEC flow for {bundle.issuer.name} "
        f"(CIK {cik}); {len(bundle.source_scopes)} scoped source families, "
        f"{source_count} source records with hashes, "
        f"{bundle.dossier.evidence_count} dossier records, "
        f"{len(bundle.unified_evidence_review.observations)} unified observations, "
        f"{len(bundle.unified_evidence_review.comparisons)} comparisons, "
        f"{len(bundle.warnings)} warnings"
    )
    print(
        "PASS: issuer scope, source-scope inventory, record bounds, "
        "coverage snapshot, dossier/readiness linkage and review-bundle linkage"
    )
    print(
        "INFO: empty source families and warnings remain visible; this E2E "
        "does not interpret missing evidence as zero or make accounting judgments"
    )
    _verify_case_report(bundle, start_date=start_date, end_date=end_date)
    return 0


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
