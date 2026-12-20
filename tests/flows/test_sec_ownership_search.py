from urllib.parse import parse_qs, urlsplit

import pytest

from quantmind.configs.sec_ownership_search import (
    SecBeneficialOwnershipSearchCfg,
)
from quantmind.flows import sec_ownership_search as flow_module
from quantmind.preprocess.sec_edgar import SecIssuer, SecSource


class FakeSecClient:
    def __init__(self, **kwargs):
        self.kwargs = kwargs
        self.urls = []

    async def __aenter__(self):
        return self

    async def __aexit__(self, *args):
        return None

    async def resolve_ticker(self, ticker):
        return SecIssuer("0000001234", "Issuer Corporation", ticker=ticker)

    async def get_json(self, url):
        self.urls.append(url)
        payload = {
            "hits": {
                "total": {"value": 1, "relation": "eq"},
                "hits": [
                    {
                        "_id": "0000099999-26-000001:sc13d.htm",
                        "_source": {
                            "adsh": "0000099999-26-000001",
                            "ciks": ["99999"],
                            "form": "SC 13D",
                            "root_forms": ["SC 13D"],
                            "file_date": "2026-02-01",
                            "period_ending": "2026-01-30",
                            "display_names": ["Reporting Person"],
                        },
                    }
                ],
            }
        }
        source = SecSource(
            url=url,
            sha256="d" * 64,
            retrieved_at="2026-12-20T00:00:00+00:00",
        )
        return payload, source


@pytest.mark.asyncio
async def test_search_sec_beneficial_ownership_searches_across_filers(
    monkeypatch,
):
    fake = FakeSecClient()
    monkeypatch.setattr(flow_module, "SecEdgarClient", lambda **kwargs: fake)
    cfg = SecBeneficialOwnershipSearchCfg(
        user_agent="QuantMind research contact@example.org",
        query_terms=("ISSR", "Issuer Corporation"),
        start_date="2020-01-01",
        end_date="2026-12-20",
        max_pages_per_query=2,
    )

    result = await flow_module.search_sec_beneficial_ownership("ISSR", cfg=cfg)

    assert result.queries == ("Issuer Corporation", "ISSR")
    assert len(result.pages) == 2
    assert len(result.hits) == 1
    assert result.hits[0].filer_cik == "0000099999"
    assert result.hits[0].query == "Issuer Corporation"
    assert len(result.sources) == 2
    assert "ciks" not in parse_qs(urlsplit(fake.urls[0]).query)
    assert result.warnings == ()
