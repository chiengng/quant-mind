"""Tests for acquiring primary docs and EFTS-matched exhibits from 13D/G hits."""

from datetime import date
from types import SimpleNamespace

import pytest

from quantmind.flows import sec_ownership_search as flow
from quantmind.preprocess.sec_edgar import (
    SecFiling,
    SecFilingArchive,
    SecFilingArchiveArtifact,
    SecFilingDocument,
    SecIssuer,
    SecSource,
)
from quantmind.preprocess.sec_ownership_search import (
    SecOwnershipSearchCollection,
    SecOwnershipSearchHit,
)


def _hit(accession: str, filename: str) -> SecOwnershipSearchHit:
    search_source = SecSource(
        "https://efts.sec.gov/LATEST/search-index?q=Example",
        "a" * 64,
        "2026-12-20T10:00:00+00:00",
    )
    return SecOwnershipSearchHit(
        accession_number=accession,
        filer_cik="0000005678",
        filer_ciks=("0000005678",),
        form="SC 13D/A",
        root_form="SC 13D",
        filing_date=date(2025, 5, 1),
        report_date=date(2025, 4, 28),
        filename=filename,
        document_type="SC 13D/A",
        document_description="Schedule 13D amendment",
        display_names=("Reporting Person LLC",),
        document_url=(
            "https://www.sec.gov/Archives/edgar/data/5678/"
            f"{accession.replace('-', '')}/{filename}"
        ),
        query="Example Corporation",
        source=search_source,
    )


def _filing(hit: SecOwnershipSearchHit, primary: str) -> SecFiling:
    return SecFiling(
        cik=hit.filer_cik,
        accession_number=hit.accession_number,
        form=hit.form,
        filing_date=hit.filing_date,
        report_date=hit.report_date,
        primary_document=primary,
        primary_doc_description="Schedule 13D amendment",
    )


def _source(filing: SecFiling, filename: str, digest: str) -> SecSource:
    return SecSource(
        filing.document_url.rsplit("/", 1)[0] + "/" + filename,
        digest * 64 if len(digest) == 1 else digest,
        "2026-12-20T10:01:00+00:00",
    )


def _archive(filing: SecFiling, matched_filename: str) -> SecFilingArchive:
    primary_source = _source(filing, filing.primary_document, "b")
    matched_source = _source(filing, matched_filename, "c")
    manifest_source = _source(filing, "index.json", "d")
    return SecFilingArchive(
        filing=filing,
        manifest_source=manifest_source,
        listed_file_count=2,
        downloaded_bytes=170,
        artifacts=(
            SecFilingArchiveArtifact(
                filing=filing,
                filename=filing.primary_document,
                declared_size=80,
                content_type="text/html",
                content="PRIMARY DOCUMENT: Schedule 13D amendment; Item 2.",
                extraction_status="html_extracted",
                source=primary_source,
                is_primary=True,
            ),
            SecFilingArchiveArtifact(
                filing=filing,
                filename=matched_filename,
                declared_size=90,
                content_type="text/html",
                content="MATCHED EXHIBIT: material agreement; voting power.",
                extraction_status="html_extracted",
                source=matched_source,
                is_primary=False,
            ),
        ),
        warnings=(),
    )


def _search(*hits: SecOwnershipSearchHit) -> SecOwnershipSearchCollection:
    return SecOwnershipSearchCollection(
        queries=("Example Corporation",),
        pages=(),
        hits=hits,
        sources=(hits[0].source,) if hits else (),
        warnings=(),
    )


def _config(*, max_documents: int = 10):
    cfg = SimpleNamespace(
        user_agent="Research contact@example.org",
        timeout_seconds=30.0,
        max_response_bytes=1_000_000,
        min_request_interval_seconds=0.12,
        max_candidate_documents=max_documents,
        max_candidate_document_bytes=20_000_000,
    )
    archive_cfg = SimpleNamespace(
        user_agent=cfg.user_agent,
        timeout_seconds=30.0,
        max_response_bytes=1_000_000,
        min_request_interval_seconds=0.12,
        max_artifacts=20,
        max_manifest_entries=100,
        max_artifact_bytes=20_000_000,
        max_total_artifact_bytes=100_000_000,
        max_archive_entries=100,
        max_archive_uncompressed_bytes=100_000_000,
        retain_raw_content=True,
    )
    return cfg, archive_cfg


@pytest.mark.asyncio
async def test_resolves_primary_and_keeps_exhibit_match_separate(monkeypatch):
    target = SecIssuer("0000001234", "Example Corporation")
    hit = _hit("0000005678-25-000099", "ex99-1.htm")
    actual_filing = _filing(hit, "sc13da.htm")
    archive = _archive(actual_filing, hit.filename)
    submission_source = SecSource(
        "https://data.sec.gov/submissions/CIK0000005678.json",
        "e" * 64,
        "2026-12-20T10:00:15+00:00",
    )

    class FakeClient:
        async def __aenter__(self):
            return self

        async def __aexit__(self, *_args):
            return None

        async def get_filings(self, cik, *, forms, start_date, end_date):
            assert cik == hit.filer_cik
            assert forms == (hit.form,)
            assert start_date == hit.filing_date
            assert end_date == hit.filing_date
            return (
                SecIssuer(hit.filer_cik, "Reporting Person LLC"),
                (actual_filing,),
                (submission_source,),
            )

        async def get_filing_archive(self, filing, **kwargs):
            assert filing.primary_document == "sc13da.htm"
            assert kwargs["primary_document_is_known"] is True
            return archive

        async def get_filing_document(self, *_args, **_kwargs):
            raise AssertionError("both primary and matched docs should come from archive")

    monkeypatch.setattr(flow, "SecEdgarClient", lambda **_kwargs: FakeClient())
    cfg, archive_cfg = _config()
    result = await flow.collect_sec_beneficial_ownership_documents(
        target, _search(hit), cfg=cfg, archive_cfg=archive_cfg
    )

    assert result.issuer is target
    assert len(result.documents) == 1
    candidate = result.documents[0]
    assert candidate.search_hit is hit
    assert candidate.filing.primary_document == "sc13da.htm"
    assert candidate.primary_document_resolved is True
    assert candidate.archive is archive
    assert candidate.primary_document is not None
    assert candidate.primary_document.source.url.endswith("/sc13da.htm")
    assert candidate.matched_document is not None
    assert candidate.matched_document.source.url.endswith("/ex99-1.htm")
    assert candidate.primary_document.source.sha256 != (
        candidate.matched_document.source.sha256
    )
    assert result.sources == (
        submission_source,
        candidate.primary_document.source,
        candidate.matched_document.source,
        archive.manifest_source,
    )


@pytest.mark.asyncio
async def test_document_download_limit_is_explicit(monkeypatch):
    target = SecIssuer("0000001234", "Example Corporation")
    hits = (
        _hit("0000005678-25-000099", "ex99-1.htm"),
        _hit("0000005678-25-000100", "ex99-2.htm"),
    )
    filing = _filing(hits[0], "sc13da.htm")
    archive = _archive(filing, hits[0].filename)

    class FakeClient:
        async def __aenter__(self):
            return self

        async def __aexit__(self, *_args):
            return None

        async def get_filings(self, *_args, **_kwargs):
            return SecIssuer(hits[0].filer_cik, "Reporting Person"), (filing,), ()

        async def get_filing_archive(self, *_args, **_kwargs):
            return archive

    monkeypatch.setattr(flow, "SecEdgarClient", lambda **_kwargs: FakeClient())
    cfg, archive_cfg = _config(max_documents=1)
    result = await flow.collect_sec_beneficial_ownership_documents(
        target, _search(*hits), cfg=cfg, archive_cfg=archive_cfg
    )

    assert len(result.documents) == 1
    assert result.documents[0].primary_document is not None
    assert result.documents[0].matched_document is not None
    assert any("Downloaded 1 of 2" in warning for warning in result.warnings)


@pytest.mark.asyncio
async def test_unresolved_primary_is_not_inferred_from_exhibit_hit(monkeypatch):
    target = SecIssuer("0000001234", "Example Corporation")
    hit = _hit("0000005678-25-000099", "ex99-1.htm")
    matched_filing = _filing(hit, "ex99-1.htm")
    matched_document = SecFilingDocument(
        filing=matched_filing,
        content="Matched exhibit text.",
        content_type="text/html",
        source=_source(matched_filing, hit.filename, "f"),
    )
    submission_source = SecSource(
        "https://data.sec.gov/submissions/CIK0000005678.json",
        "e" * 64,
        "2026-12-20T10:00:15+00:00",
    )

    class FakeClient:
        async def __aenter__(self):
            return self

        async def __aexit__(self, *_args):
            return None

        async def get_filings(self, *_args, **_kwargs):
            return SecIssuer(hit.filer_cik, "Reporting Person"), (), (
                submission_source,
            )

        async def get_filing_archive(self, filing, **kwargs):
            assert kwargs["primary_document_is_known"] is False
            assert filing.primary_document == hit.filename
            raise ValueError("manifest unavailable")

        async def get_filing_document(self, filing, *, max_bytes):
            assert filing.primary_document == hit.filename
            assert max_bytes == 20_000_000
            return matched_document

    monkeypatch.setattr(flow, "SecEdgarClient", lambda **_kwargs: FakeClient())
    cfg, archive_cfg = _config()
    result = await flow.collect_sec_beneficial_ownership_documents(
        target, _search(hit), cfg=cfg, archive_cfg=archive_cfg
    )

    candidate = result.documents[0]
    assert candidate.primary_document_resolved is False
    assert candidate.primary_document is None
    assert candidate.matched_document is matched_document
    assert candidate.archive is None
    assert candidate.submission_sources == (submission_source,)
    assert result.sources == (submission_source, matched_document.source)
    assert any("not assumed to be primary" in warning for warning in result.warnings)
