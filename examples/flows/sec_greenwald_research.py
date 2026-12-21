"""Example orchestration of the SEC source families used for Greenwald research.

Official SEC DERA ZIP archives are auto-discovered by date range unless the
caller pins explicit ZIP URLs. Form 13F additionally requires a separately
verified issuer CUSIP crosswalk.
"""

from datetime import date

from quantmind.configs.sec_edgar import (
    SecFilingArchiveCfg,
    SecFinancialsCfg,
    SecFinancialStatementNotesCfg,
    SecForm13FCfg,
    SecInlineXbrlCfg,
    SecInsiderTransactionsCfg,
    SecTaxonomyCfg,
    SecXbrlInstanceCfg,
)
from quantmind.configs.sec_ownership_search import (
    SecBeneficialOwnershipSearchCfg,
)
from quantmind.flows import collect_sec_greenwald_research


async def collect_greenwald_bundle(
    ticker_or_cik: str,
    *,
    user_agent: str,
    start_date: date,
    end_date: date,
    notes_dataset_urls: tuple[str, ...] = (),
    insider_dataset_urls: tuple[str, ...] = (),
    cusips: tuple[str, ...] = (),
    form13f_dataset_urls: tuple[str, ...] = (),
):
    """Run every configured SEC source family and return the evidence bundle."""
    form13f_cfg = (
        SecForm13FCfg(
            user_agent=user_agent,
            forms=("13F-HR", "13F-HR/A"),
            start_date=start_date,
            end_date=end_date,
            dataset_urls=form13f_dataset_urls,
        )
        if cusips
        else None
    )
    return await collect_sec_greenwald_research(
        ticker_or_cik,
        financials_cfg=SecFinancialsCfg(
            user_agent=user_agent,
            forms=("10-K", "10-Q", "8-K", "DEF 14A", "DEFA14A"),
            start_date=start_date,
            end_date=end_date,
        ),
        financial_statement_notes_cfg=SecFinancialStatementNotesCfg(
            user_agent=user_agent,
            start_date=start_date,
            end_date=end_date,
            dataset_urls=notes_dataset_urls,
        ),
        filing_archive_cfg=SecFilingArchiveCfg(
            user_agent=user_agent,
            forms=(
                "10-K",
                "10-Q",
                "8-K",
                "DEF 14A",
                "DEFA14A",
                "SC 13D",
                "SC 13D/A",
                "SC 13G",
                "SC 13G/A",
                "3",
                "4",
                "5",
            ),
            start_date=start_date,
            end_date=end_date,
            max_documents=250,
            retain_raw_content=True,
        ),
        inline_xbrl_cfg=SecInlineXbrlCfg(
            user_agent=user_agent,
            forms=("10-K", "10-Q"),
            start_date=start_date,
            end_date=end_date,
            max_documents=250,
        ),
        xbrl_instance_cfg=SecXbrlInstanceCfg(
            user_agent=user_agent,
            forms=("10-K", "10-Q"),
            start_date=start_date,
            end_date=end_date,
            max_documents=250,
        ),
        taxonomy_cfg=SecTaxonomyCfg(
            user_agent=user_agent,
            forms=("10-K", "10-Q"),
            start_date=start_date,
            end_date=end_date,
            max_documents=250,
        ),
        ownership_search_cfg=SecBeneficialOwnershipSearchCfg(
            user_agent=user_agent,
            query_terms=(ticker_or_cik,),
            start_date=start_date,
            end_date=end_date,
        ),
        insider_transactions_cfg=SecInsiderTransactionsCfg(
            user_agent=user_agent,
            start_date=start_date,
            end_date=end_date,
            dataset_urls=insider_dataset_urls,
        ),
        form13f_cfg=form13f_cfg,
        cusips=cusips,
    )


# Usage:
# bundle = await collect_greenwald_bundle(
#     "AAPL",
#     user_agent="MyResearchApp analyst@example.com",
#     notes_dataset_urls=(),       # empty means auto-discover official SEC ZIPs
#     insider_dataset_urls=(),     # empty means auto-discover official SEC ZIPs
#     start_date=date(2016, 1, 1),
#     end_date=date(2026, 12, 21),
#     cusips=(),  # add only from a reviewed security crosswalk
# )
# for record in bundle.dossier.by_topic("ownership"):
#     print(record.association_status, record.filing_document_url)
