import pytest
from pydantic import ValidationError

from quantmind.configs.sec_ownership_search import (
    SecBeneficialOwnershipSearchCfg,
)


def test_beneficial_ownership_search_config_accepts_cross_filer_queries():
    cfg = SecBeneficialOwnershipSearchCfg(
        user_agent="QuantMind research contact@example.org",
        query_terms=("AAPL", "Apple Inc.", "0000320193"),
    )
    assert cfg.forms == ("SC 13D", "SC 13D/A", "SC 13G", "SC 13G/A")
    assert cfg.max_pages_per_query == 10
    assert cfg.max_hits == 1_000


@pytest.mark.parametrize(
    "terms",
    [(), ("",), ("AAPL", "AAPL")],
)
def test_beneficial_ownership_search_config_rejects_bad_terms(terms):
    with pytest.raises(ValidationError):
        SecBeneficialOwnershipSearchCfg(
            user_agent="QuantMind research contact@example.org",
            query_terms=terms,
        )


def test_beneficial_ownership_search_config_rejects_non_ownership_forms():
    with pytest.raises(ValidationError):
        SecBeneficialOwnershipSearchCfg(
            user_agent="QuantMind research contact@example.org",
            query_terms=("AAPL",),
            forms=("10-K",),
        )
