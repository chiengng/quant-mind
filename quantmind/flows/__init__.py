"""Apex layer — composes configs / knowledge / preprocess on the SDK.

The config-bound ``PaperFlow`` returns ``quantmind.knowledge`` values.
Deterministic operations such as ``collect_news`` return source-faithful
``quantmind.preprocess`` values. Cross-flow utilities live alongside:

- ``PaperFlow`` is the config-bound paper flow: ``PaperFlow(cfg)`` binds an
  immutable build config once and ``build(input)`` applies it per input,
  dispatching on the cfg **type** (``PaperStructureCfg`` → a self-contained
  ``PaperStructureTree``; ``PaperSemanticCfg`` → a source-first
  ``PaperSemanticResult``). ``batch_run(flow.build, inputs)`` runs every input
  under one unified setting.
- ``batch_run`` runs any flow over a list of inputs with bounded
  concurrency and aggregated results.
- ``BatchResult`` is the shape returned by ``batch_run``.
- ``UnsupportedContentTypeError`` is raised when a paper pipeline does not
  resolve a page-aware PDF.
- ``PaperStructureError`` is raised when structure building exceeds its
  runtime boundary.
"""

from quantmind.flows.batch import BatchResult, batch_run
from quantmind.flows.news import collect_news
from quantmind.flows.paper import (
    PaperFlow,
    PaperStructureError,
    UnsupportedContentTypeError,
)
from quantmind.flows.greenwald_case_assembly import (
    GreenwaldCaseResearchBundle,
    assemble_greenwald_research_case,
)
from quantmind.flows.sec_edgar import (
    collect_sec_filing_archive,
    collect_sec_filing_documents,
    collect_sec_financial_statement_notes,
    collect_sec_financials,
    collect_sec_form13f_holdings,
    collect_sec_inline_xbrl,
    collect_sec_insider_transactions,
    collect_sec_taxonomy,
    collect_sec_xbrl_instances,
)
from quantmind.flows.sec_greenwald_research import (
    SecGreenwaldResearchBundle,
    SecGreenwaldSourceScope,
    collect_sec_greenwald_research,
)
from quantmind.flows.sec_ownership_search import search_sec_beneficial_ownership
from quantmind.knowledge import PaperCitationValidationError

__all__ = [
    "BatchResult",
    "PaperCitationValidationError",
    "PaperFlow",
    "PaperStructureError",
    "UnsupportedContentTypeError",
    "GreenwaldCaseResearchBundle",
    "assemble_greenwald_research_case",
    "batch_run",
    "collect_news",
    "search_sec_beneficial_ownership",
    "SecGreenwaldResearchBundle",
    "SecGreenwaldSourceScope",
    "collect_sec_greenwald_research",
    "collect_sec_filing_archive",
    "collect_sec_filing_documents",
    "collect_sec_form13f_holdings",
    "collect_sec_insider_transactions",
    "collect_sec_financials",
    "collect_sec_financial_statement_notes",
    "collect_sec_inline_xbrl",
    "collect_sec_taxonomy",
    "collect_sec_xbrl_instances",
]
