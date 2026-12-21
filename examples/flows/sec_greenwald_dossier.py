"""Example composition of previously collected SEC evidence."""

from quantmind.preprocess import (
    SecIssuer,
    SecGreenwaldDossier,
    SecUnifiedFinancialEvidenceIndex,
    SecFilingNarrativeIndex,
    SecFilingTableIndex,
    SecCapitalStructureRiskIndex,
    SecOwnershipSearchCollection,
    SecInsiderTransactionsCollection,
    SecForm13FCollection,
    SecEvidenceCoverageReport,
    index_sec_greenwald_dossier,
)


def build_greenwald_dossier(
    issuer: SecIssuer,
    *,
    financial_evidence: SecUnifiedFinancialEvidenceIndex | None = None,
    filing_narratives: SecFilingNarrativeIndex | None = None,
    filing_tables: SecFilingTableIndex | None = None,
    capital_structure_risk: SecCapitalStructureRiskIndex | None = None,
    ownership_search: SecOwnershipSearchCollection | None = None,
    insider_transactions: SecInsiderTransactionsCollection | None = None,
    form13f: SecForm13FCollection | None = None,
    coverage_report: SecEvidenceCoverageReport | None = None,
) -> SecGreenwaldDossier:
    """Combine source-specific results without changing their meaning."""
    return index_sec_greenwald_dossier(
        issuer=issuer,
        financial_evidence=financial_evidence,
        filing_narratives=filing_narratives,
        filing_tables=filing_tables,
        capital_structure_risk=capital_structure_risk,
        ownership_search=ownership_search,
        insider_transactions=insider_transactions,
        form13f=form13f,
        coverage_report=coverage_report,
    )


# Build the inputs using the source-specific SEC collectors and indexers.
# Then pass their results to build_greenwald_dossier(...).
#
# Example research navigation:
#
# dossier = build_greenwald_dossier(
#     issuer=financials.issuer,
#     financial_evidence=financial_index,
#     filing_narratives=narrative_index,
#     filing_tables=table_index,
#     capital_structure_risk=risk_index,
#     ownership_search=ownership_candidates,
#     insider_transactions=insider_data,
#     form13f=institutional_data,
#     coverage_report=coverage_report,
# )
# for record in dossier.by_topic("ownership"):
#     print(record.association_status, record.filing_document_url)
# for candidate in dossier.comparison_candidates:
#     print(candidate.concept, candidate.evidence_ids)
