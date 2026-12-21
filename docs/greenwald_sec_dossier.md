# Unified Greenwald SEC evidence dossier

The dossier combines already-collected SEC evidence into one issuer-scoped
research index. It is the integration layer after acquisition and extraction;
it does not issue SEC requests or replace the source-specific collectors.

## What it joins

The index can combine:

- Unified Company Facts, Financial Statement and Notes, Inline XBRL and native
  XBRL observations.
- Filing narrative sections, addressable tables and footnotes.
- Capital-structure and risk discovery leads.
- Cross-filer Schedule 13D/G search candidates.
- Form 3/4/5 insider dataset rows and CUSIP-filtered 13F dataset rows.
- The Phase 24 source-coverage report and its acquisition warnings.

The caller supplies the issuer identity explicitly. Issuer-scoped inputs are
checked against that CIK before they are combined. The original source object
is retained on every dossier record; the dossier does not flatten away the
underlying typed record.

## Example

The objects below are results from the existing SEC collectors and indexers.
Build them using their own documented configurations and pass the results
together only after selecting the desired issuer and time window.

~~~python
from quantmind.preprocess import index_sec_greenwald_dossier

dossier = index_sec_greenwald_dossier(
    issuer=company_financials.issuer,
    financial_evidence=financial_evidence,
    filing_narratives=narrative_index,
    filing_tables=table_index,
    capital_structure_risk=risk_index,
    ownership_search=ownership_candidates,
    insider_transactions=insider_collection,
    form13f=form13f_collection,
    coverage_report=coverage_report,
)

for item in dossier.by_topic("asset_value"):
    print(
        item.concept,
        item.raw_value,
        item.unit,
        item.accession_number,
        item.source_url,
    )

for item in dossier.search("debt maturity"):
    print(item.evidence_kind, item.filing_document_url or item.source_url)

for comparison in dossier.comparison_candidates:
    print(comparison.concept, comparison.evidence_ids)
~~~

## Association and provenance semantics

| Input | Dossier association | Interpretation |
|---|---|---|
| Company Facts, Financial Statement and Notes, Inline/native XBRL | **issuer_filing_source** | Observation is attached to the issuer's filing/source record; alternative observations remain separate. |
| Narrative sections, tables, footnotes and risk leads | **issuer_filing_source** | Evidence is located in an issuer filing artifact or a derived source-linked index. |
| Insider Transactions dataset | **issuer_cik_filtered_dataset** | SEC dataset submission rows were selected by issuer CIK; reporting-owner records remain distinct. |
| Full-text Schedule 13D/G search | **cross_filer_search_candidate** | A search result may mention the issuer. Verify subject issuer, security class, CUSIP, reporting persons and ownership disclosures in the original filing. |
| Form 13F dataset | **cusip_filtered_candidate** | The row matched a caller-supplied CUSIP. The dossier cannot prove that the CUSIP maps to the issuer or that the manager is a beneficial owner. |

For a 13D/G hit, the source URL and SHA-256 identify the SEC full-text
search response that produced the candidate. The filing-document URL identifies
the matching SEC Archives document. The search-response hash is not represented
as a hash of the filing itself. The full filing archive still needs to be
downloaded and parsed before its subject issuer and cover-page details can be
treated as verified evidence.

The dossier preserves accession, form, filing date and report date. Amendment
filings remain separate filing-history entries; records are not collapsed by
issuer, filer or date. The exact source record is available through the
source_record field, including the upstream typed evidence object and its own
underlying record.

## Navigation and comparison

- by_topic(topic) returns every indexed record tagged to a Greenwald research
  topic.
- by_type(kind) returns one evidence family.
- by_accession(accession) returns all records tied to that exact accession.
- search(text) searches retained narrative/table text, source labels,
  concepts, filenames and matched discovery terms.
- filing_history groups locators by accession, form and filer. It does not
  combine amendments or different reporting persons.
- comparison_candidates groups financial observations only when their
  concept, period, unit and dimensions match exactly across more than one
  source family. These are comparison sets, not findings of conflict and not
  a selection of the correct value.

Topic coverage has three states: evidence_available, candidate_only and
no_indexed_evidence. The last state means that no matching record was present
in the supplied collections. It does not mean that no relevant SEC filing
exists. The upstream Phase 24 coverage report remains attached and its warnings
are copied into the dossier warnings.

Topic labels are conservative discovery hints. A record may map to multiple
topics or to other_sec_evidence; a label is not an accounting conclusion.

## Boundaries

The dossier does not:

- Fetch SEC records, backfill archives or resolve an ownership candidate.
- Decide which amendment or duplicate observation is authoritative.
- Normalize accounting facts, infer missing values or calculate valuation.
- Establish replacement cost, liquidation value, sustainable maintenance
  expenditure, market share, retention, pricing power or franchise durability.
- Infer beneficial ownership from a Form 13F manager position.
- Treat a missing topic, empty result or source-coverage gap as proof of absence.

Greenwald research judgments and evidence outside the SEC remain separate
workstreams. Market data, competitor and industry evidence, asset-condition
research and other external inputs must be attached through their own
source-aware research processes.
