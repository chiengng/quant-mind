"""Tests for acquiring original documents and exhibits from EFTS candidates."""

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


def _archive(filing: SecFiling) -> SecFilingArchive:
    primary_source = SecSource(
        filing.document_url,
        "b" * 64,
        "2026-12-20T10:01:00+00:00",
    )
    exhibit_source = SecSource(
        filing.document_url.rsplit("/", 1)[0] + "/ex99-1.htm",
        "c" * 64,
        "2026-12-20T10:02:00+00:00",
    )
    manifest_source = SecSource(
        filing.document_url.rsplit("/", 1)[0] + "/index.json",
        "d" * 64,
        "2026-12-20T10:00:30+00:00",
    )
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
                content="Schedule 13D amendment text: Item 2 reports the filer.",
                extraction_status="html_extracted",
                source=primary_source,
                is_primary=True,
            ),
            SecFilingArchiveArtifact(
                filing=filing,
                filename="ex99-1.htm",
                declared_size=90,
                content_type="text/html",
                content=(
                    "Material Agreement. The reporting person may nominate "
                    "two directors and has consent rights."
                ),
                extraction_status="html_extracted",
                source=exhibit_source,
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
async def test_downloads_primary_document_manifest_and_exhibits(monkeypatch):
    target = SecIssuer("0000001234", "Example Corporation")
    hit = _hit("0000005678-25-000099", "sc13da.htm")
    archive = _archive(
        SecFiling(
            cik=hit.filer_cik,
            accession_number=hit.accession_number,
            form=hit.form,
            filing_date=hit.filing_date,
            report_date=hit.report_date,
            primary_document=hit.filename,
            primary_doc_description=hit.document_description,
        )
    )

    class FakeClient:
        async def __aenter__(self):
            return self

        async def __aexit__(self, *_args):
            return None

        async def get_filing_archive(self, filing, **kwargs):
            assert filing.document_url == hit.document_url
            assert kwargs["max_artifacts"] == 20
            return archive

        async def get_filing_document(self, *_args, **_kwargs):
            raise AssertionError("archive primary artifact should be reused")

    monkeypatch.setattr(flow, "SecEdgarClient", lambda **_kwargs: FakeClient())
    cfg, archive_cfg = _config()
    result = await flow.collect_sec_beneficial_ownership_documents(
        target, _search(hit), cfg=cfg, archive_cfg=archive_cfg
    )

    assert result.issuer is target
    assert len(result.documents) == 1
    candidate = result.documents[0]
    assert candidate.search_hit is hit
    assert candidate.archive is archive
    assert candidate.document is not None
    assert candidate.document.source.sha256 == "b" * 64
    assert candidate.document.source.sha256 != hit.source.sha256
    assert result.sources == (
        candidate.document.source,
        archive.manifest_source,
        archive.artifacts[1].source,
    )


@pytest.mark.asyncio
async def test_document_download_limit_is_explicit(monkeypatch):
    target = SecIssuer("0000001234", "Example Corporation")
    hits = (
        _hit("0000005678-25-000099", "one.htm"),
        _hit("0000005678-25-000100", "two.htm"),
    )

    class FakeClient:
        async def __aenter__(self):
            return self

        async def __aexit__(self, *_args):
            return None

        async def get_filing_archive(self, filing, **_kwargs):
            return _archive(filing)

    monkeypatch.setattr(flow, "SecEdgarClient", lambda **_kwargs: FakeClient())
    cfg, archive_cfg = _config(max_documents=1)
    result = await flow.collect_sec_beneficial_ownership_documents(
        target, _search(*hits), cfg=cfg, archive_cfg=archive_cfg
    )

    assert len(result.documents) == 1
    assert result.documents[0].archive is not None
    assert any("Downloaded 1 of 2" in warning for warning in result.warnings)


@pytest.mark.asyncio
async def test_archive_failure_falls_back_to_bounded_primary_document(
    monkeypatch,
):
    target = SecIssuer("0000001234", "Example Corporation")
    hit = _hit("0000005678-25-000099", "sc13da.htm")
    filing = SecFiling(
        cik=hit.filer_cik,
        accession_number=hit.accession_number,
        form=hit.form,
        filing_date=hit.filing_date,
        report_date=hit.report_date,
        primary_document=hit.filename,
    )
    document = SecFilingDocument(
        filing=filing,
        content="Fallback primary filing content.",
        content_type="text/html",
        source=SecSource(
            hit.document_url, "e" * 64, "2026-12-20T10:01:00+00:00"
        ),
    )

    class FakeClient:
        async def __aenter__(self):
            return self

        async def __aexit__(self, *_args):
            return None

        async def get_filing_archive(self, *_args, **_kwargs):
            raise ValueError("manifest unavailable")

        async def get_filing_document(self, requested_filing, *, max_bytes):
            assert requested_filing.document_url == hit.document_url
            assert max_bytes == 20_000_000
            return document

    monkeypatch.setattr(flow, "SecEdgarClient", lambda **_kwargs: FakeClient())
    cfg, archive_cfg = _config()
    result = await flow.collect_sec_beneficial_ownership_documents(
        target, _search(hit), cfg=cfg, archive_cfg=archive_cfg
    )

    assert result.documents[0].document is document
    assert result.documents[0].archive is None
    assert result.sources == (document.source,)
    assert any("manifest unavailable" in warning for warning in result.warnings)
