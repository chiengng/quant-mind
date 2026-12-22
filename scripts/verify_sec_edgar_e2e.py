"""Bounded live smoke test for the public SEC EDGAR API."""

import asyncio
import os
import sys
from datetime import date

from quantmind.configs.sec_edgar import (
    SecFilingDocumentsCfg,
    SecFinancialsCfg,
    SecInlineXbrlCfg,
)
from quantmind.flows.sec_edgar import (
    collect_sec_filing_documents,
    collect_sec_financials,
    collect_sec_inline_xbrl,
)


async def main() -> int:
    """Run a small live SEC API smoke test when a contact identity is configured."""
    user_agent = os.environ.get("SEC_USER_AGENT")
    if not user_agent:
        print(
            "ERROR: SEC_USER_AGENT is required; configure it as a GitHub "
            "Actions secret or set it in the local environment.",
            file=sys.stderr,
        )
        return 2
    cfg = SecFinancialsCfg(
        user_agent=user_agent,
        start_date=date(2023, 1, 1),
        end_date=date.today(),
        min_request_interval_seconds=0.12,
    )
    result = await collect_sec_financials("AAPL", cfg=cfg)
    if not result.filings:
        raise AssertionError("AAPL returned no matching SEC filings")
    if not result.sources or any(
        not source.sha256 for source in result.sources
    ):
        raise AssertionError("SEC source hashes are missing")
    print(
        f"PASS: {result.issuer.name}: {len(result.filings)} filings, "
        f"{len(result.facts)} facts, "
        f"{len(result.normalized)} normalized metrics"
    )
    document_cfg = SecFilingDocumentsCfg(
        user_agent=user_agent,
        start_date=date(2023, 1, 1),
        end_date=date.today(),
        max_documents=1,
        max_document_bytes=30_000_000,
        min_request_interval_seconds=0.12,
    )
    document_result = await collect_sec_filing_documents(
        "AAPL", cfg=document_cfg
    )
    if not document_result.documents:
        raise AssertionError("AAPL returned no primary filing documents")
    document = document_result.documents[0]
    if len(document.content) < 1_000 or not document.source.sha256:
        raise AssertionError("SEC primary filing document extraction is empty")
    print(
        f"PASS: {document.filing.form} primary document: "
        f"{len(document.content)} characters, "
        f"SHA-256 {document.source.sha256}"
    )
    inline_cfg = SecInlineXbrlCfg(
        user_agent=user_agent,
        start_date=date(2023, 1, 1),
        end_date=date.today(),
        max_documents=1,
        max_document_bytes=30_000_000,
        min_request_interval_seconds=0.12,
    )
    inline_result = await collect_sec_inline_xbrl("AAPL", cfg=inline_cfg)
    if not inline_result.documents:
        raise AssertionError("AAPL returned no Inline XBRL documents")
    inline_document = inline_result.documents[0]
    inline_data = inline_document.data
    if (
        not inline_data.facts
        or not inline_data.contexts
        or not inline_data.units
    ):
        raise AssertionError(
            "SEC Inline XBRL extraction returned no facts, contexts or units"
        )
    numeric_facts = sum(
        fact.decimal_value is not None for fact in inline_data.facts
    )
    if numeric_facts == 0:
        raise AssertionError(
            "SEC Inline XBRL extraction returned no safely parsed numeric facts"
        )
    print(
        f"PASS: {inline_document.filing.form} Inline XBRL: "
        f"{len(inline_data.facts)} facts, {len(inline_data.contexts)} contexts, "
        f"{len(inline_data.units)} units, {numeric_facts} numeric values; "
        f"SHA-256 {inline_document.source.sha256}"
    )
    return 0


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
