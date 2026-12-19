"""Public deterministic SEC financial collection operation."""

from quantmind.configs.sec_edgar import SecFinancialsCfg
from quantmind.preprocess.sec_edgar import SecEdgarClient, SecFinancials


async def collect_sec_financials(
    ticker_or_cik: str, *, cfg: SecFinancialsCfg
) -> SecFinancials:
    """Collect SEC filing metadata and standard Company Facts for one issuer.

    The operation is deterministic and does not invoke an LLM. Network access
    is limited to SEC public JSON endpoints.
    """
    async with SecEdgarClient(
        user_agent=cfg.user_agent,
        timeout=cfg.timeout_seconds,
        max_bytes=cfg.max_response_bytes,
        min_interval=cfg.min_request_interval_seconds,
    ) as client:
        return await client.collect(
            ticker_or_cik,
            forms=cfg.forms,
            start_date=cfg.start_date,
            end_date=cfg.end_date,
        )
