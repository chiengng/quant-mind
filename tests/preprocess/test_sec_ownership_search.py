from datetime import date

import pytest

from quantmind.preprocess.sec_edgar import SecSource
from quantmind.preprocess.sec_ownership_search import (
    parse_sec_ownership_search_page,
)


def test_parse_sec_ownership_search_page_preserves_joint_filers_and_source():
    source = SecSource(
        url="https://efts.sec.gov/LATEST/search-index?q=issuer",
        sha256="a" * 64,
        retrieved_at="2026-12-20T10:00:00+00:00",
    )
    payload = {
        "hits": {
            "total": {"value": 2, "relation": "eq"},
            "hits": [
                {
                    "_id": "0001234567-26-000001:sc13d.htm",
                    "_source": {
                        "adsh": "0001234567-26-000001",
                        "ciks": ["1234567", "7654321"],
                        "form": "SC 13D/A",
                        "root_forms": ["SC 13D"],
                        "file_date": "2026-03-04",
                        "period_ending": "2026-02-28",
                        "file_type": "SC 13D/A",
                        "file_description": "Schedule 13D amendment",
                        "display_names": ["Reporting Person (CIK 0001234567)"],
                    },
                },
                {
                    "_id": "0001234567-26-000002:ex99.htm",
                    "_source": {
                        "adsh": "0001234567-26-000002",
                        "ciks": ["1234567"],
                        "form": "10-K",
                        "file_date": "2026-03-04",
                    },
                },
            ],
        }
    }

    page = parse_sec_ownership_search_page(
        payload, query="Issuer Corp", offset=0, source=source
    )

    assert page.total == 2
    assert page.total_relation == "eq"
    assert len(page.hits) == 1
    hit = page.hits[0]
    assert hit.accession_number == "0001234567-26-000001"
    assert hit.filer_cik == "0001234567"
    assert hit.filer_ciks == ("0001234567", "0007654321")
    assert hit.form == "SC 13D/A"
    assert hit.root_form == "SC 13D"
    assert hit.filing_date == date(2026, 3, 4)
    assert hit.report_date == date(2026, 2, 28)
    assert hit.document_url.endswith("/1234567/000123456726000001/sc13d.htm")
    assert hit.query == "Issuer Corp"
    assert hit.source == source


@pytest.mark.parametrize(
    "payload",
    [None, [], {}, {"hits": []}, {"hits": {"hits": "bad"}}],
)
def test_parse_sec_ownership_search_page_rejects_malformed_payload(payload):
    source = SecSource("https://example.test", "b" * 64, "2026-12-20T00:00:00Z")
    with pytest.raises(ValueError):
        parse_sec_ownership_search_page(
            payload, query="Issuer", offset=0, source=source
        )


def test_parse_sec_ownership_search_page_skips_unsafe_or_incomplete_hits():
    source = SecSource("https://example.test", "c" * 64, "2026-12-20T00:00:00Z")
    payload = {
        "hits": {
            "total": 1,
            "hits": [
                {
                    "_id": "0001234567-26-000001:../bad.htm",
                    "_source": {
                        "adsh": "0001234567-26-000001",
                        "ciks": ["1234567"],
                        "form": "SC 13D",
                        "file_date": "2026-01-01",
                    },
                }
            ],
        }
    }
    page = parse_sec_ownership_search_page(
        payload, query="Issuer", offset=0, source=source
    )
    assert page.hits == ()
