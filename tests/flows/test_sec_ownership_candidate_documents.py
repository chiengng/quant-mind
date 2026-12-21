"""Tests for acquiring original documents from cross-filer EFTS candidates."""

from datetime import date
from types import SimpleNamespace

import pytest

from quantmind.flows import sec_ownership_search as flow
from quantmind.preprocess.sec_edgar import (
    SecFiling,
    SecFilingDocument,
    SecIssuer,
    SecSource,
)
from quantmind.preprocess.sec_ownership_search import (
    SecOwnershipSearchCollection,
    SecOwnershipSearchHit,
)


def _hit(accession: str, filename: str) -> SecOwnershipSearchHit:
    source = SecSource(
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
        source=source,
    )


@pytest.mark.asyncio
async def test_downloads_original_document_and_preserves_its_distinct_hash(
    monkeypatch,
):
    target = SecIssuer("0000001234", "Example Corporation")
    hit = _hit("0000005678-25-000099", "sc13da.htm")
    search = SecOwnershipSearchCollection(
        queries=("Example Corporation",),
        pages=(),
        hits=(hit,),
        sources=(hit.source,),
        warnings=(),
    )
    filing = SecFiling(
        cik=hit.filer_cik,
        accession_number=hit.accession_number,
        form=hit.form,
        filing_date=hit.filing_date,
        report_date=hit.report_date,
        primary_document=hit.filename,
        primary_doc_description=hit.document_description,
    )
    filing_source = SecSource(
        hit.document_url,
        "b" * 64,
        "2026-12-20T10:01:00+00:00",
    )
    document = SecFilingDocument(
        filing=filing,
        content="Schedule 13D amendment text: Item 2 reports the filer.",
        content_type="text/html",
        source=filing_source,
    )

    class FakeClient:
        async def __aenter__(self):
            return self

        async def __aexit__(self, *_args):
            return None

        async def get_filing_document(self, requested_filing, *, max_bytes):
            assert requested_filing.document_url == hit.document_url
            assert max_bytes == 20_000_000
            return document

    monkeypatch.setattr(
        flow,
        "SecEdgarClient",
        lambda **_kwargs: FakeClient(),
    )
    cfg = SimpleNamespace(
        user_agent="Research contact@example.org",
        timeout_seconds=30.0,
        max_response_bytes=1_000_000,
        min_request_interval_seconds=0.12,
        max_candidate_documents=10,
        max_candidate_document_bytes=20_000_000,
    )
    result = await flow.collect_sec_beneficial_ownership_documents(
        target, search, cfg=cfg
    )

    assert result.issuer is target
    assert len(result.documents) == 1
    assert result.documents[0].search_hit is hit
    assert result.documents[0].document is document
    assert result.sources == (filing_source,)
    assert result.sources[0].sha256 != hit.source.sha256
    assert result.documents[0].document.content.startswith("Schedule 13D")


@pytest.mark.asyncio
async def test_document_download_limit_is_explicit(monkeypatch):
    target = SecIssuer("0000001234", "Example Corporation")
    hits = (
        _hit("0000005678-25-000099", "one.htm"),
        _hit("0000005678-25-000100", "two.htm"),
    )
    search = SecOwnershipSearchCollection(
        queries=("Example Corporation",),
        pages=(),
        hits=hits,
        sources=(hits[0].source,),
        warnings=(),
    )

    class FakeClient:
        async def __aenter__(self):
            return self

        async def __aexit__(self, *_args):
            return None

        async def get_filing_document(self, filing, *, max_bytes):
            return SecFilingDocument(
                filing=filing,
                content="candidate text",
                content_type="text/html",
                source=SecSource(
                    filing.document_url,
                    "c" * 64,
                    "2026-12-20T10:01:00+00:00",
                ),
            )

    monkeypatch.setattr(
        flow,
        "SecEdgarClient",
        lambda **_kwargs: FakeClient(),
    )
    cfg = SimpleNamespace(
        user_agent="Research contact@example.org",
        timeout_seconds=30.0,
        max_response_bytes=1_000_000,
        min_request_interval_seconds=0.12,
        max_candidate_documents=1,
        max_candidate_document_bytes=20_000_000,
    )
    result = await flow.collect_sec_beneficial_ownership_documents(
        target, search, cfg=cfg
    )

    assert len(result.documents) == 1
    assert any("Downloaded 1 of 2" in warning for warning in result.warnings)
