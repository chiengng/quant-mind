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

For a 13D/G hit, the search-result source hash identifies the EFTS response,
not the filing. The acquisition flow resolves the filer accession against SEC
submissions metadata and records the true primary document separately from the
exact EFTS-matched file, which may be an exhibit. It also retains the accession
manifest and bounded supporting artifacts. Every downloaded document or
attachment has its own SEC Archives URL and SHA-256. If the primary filename
cannot be resolved, the matched file is not labelled primary. All downloaded
files remain cross-filer candidates until their subject issuer, security class,
CUSIP and reporting-person disclosures are reviewed.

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


The Company Facts collector also exposes `fact_candidate_sets` for standard
US-GAAP metrics. Each set is scoped by canonical metric, unit, start/end period
and accession. If candidate tags or duplicate observations disagree
numerically, the set is marked `conflict`, no fact is selected, and the
conflicting group is excluded from normalized metrics with a warning. A
conflict-free group retains the preferred tag ordering. This is a conservative
mechanical screen, not an adjudication of which filing disclosure is correct;
custom taxonomy facts and dimensional contexts still require broader XBRL and
filing-level review.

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

## End-to-end collection

For a repeatable research run, use `quantmind.flows.collect_sec_greenwald_research`
instead of manually wiring each collector and indexer. It collects Company
Facts/submissions, Financial Statement and Notes archives, filing accession
archives, Inline XBRL, native XBRL, taxonomy, cross-filer Schedule 13D/G search
results, downloads bounded original 13D/G candidate filing documents, and
collects Form 3/4/5 datasets. It then builds the unified financial evidence,
narrative, table/footnote and capital-structure indexes, coverage report and
final dossier.

```python
from datetime import date

from quantmind.configs.sec_edgar import (
    SecFilingArchiveCfg,
    SecFinancialsCfg,
    SecFinancialStatementNotesCfg,
    SecInlineXbrlCfg,
    SecInsiderTransactionsCfg,
    SecTaxonomyCfg,
    SecXbrlInstanceCfg,
)
from quantmind.configs.sec_ownership_search import SecBeneficialOwnershipSearchCfg
from quantmind.flows import collect_sec_greenwald_research

user_agent = "MyResearchApp analyst@example.com"
start = date(2016, 1, 1)
end = date(2026, 12, 21)

bundle = await collect_sec_greenwald_research(
    "AAPL",
    financials_cfg=SecFinancialsCfg(
        user_agent=user_agent,
        start_date=start,
        end_date=end,
        forms=("10-K", "10-Q", "8-K", "DEF 14A", "DEFA14A"),
    ),
    financial_statement_notes_cfg=SecFinancialStatementNotesCfg(
        user_agent=user_agent,
        start_date=start,
        end_date=end,
        max_period_archives=96,
    ),
    filing_archive_cfg=SecFilingArchiveCfg(
        user_agent=user_agent,
        start_date=start,
        end_date=end,
        forms=("10-K", "10-Q", "8-K", "DEF 14A", "DEFA14A", "SC 13D", "SC 13G"),
        max_documents=250,
        retain_raw_content=True,
    ),
    inline_xbrl_cfg=SecInlineXbrlCfg(
        user_agent=user_agent,
        start_date=start,
        end_date=end,
        max_documents=250,
    ),
    xbrl_instance_cfg=SecXbrlInstanceCfg(
        user_agent=user_agent,
        start_date=start,
        end_date=end,
        max_documents=250,
    ),
    taxonomy_cfg=SecTaxonomyCfg(
        user_agent=user_agent,
        start_date=start,
        end_date=end,
        max_documents=10,
    ),
    ownership_search_cfg=SecBeneficialOwnershipSearchCfg(
        user_agent=user_agent,
        query_terms=("AAPL", "Apple Inc."),
        start_date=start,
        end_date=end,
    ),
    insider_transactions_cfg=SecInsiderTransactionsCfg(
        user_agent=user_agent,
        start_date=start,
        end_date=end,
        max_period_archives=96,
    ),
    # Only include a verified external CUSIP crosswalk; do not infer CUSIPs
    # from a ticker.
)

for item in bundle.dossier.by_topic("asset_value"):
    print(item.concept, item.raw_value, item.source_url)
```

The DERA dataset configs discover official SEC ZIP links automatically from
their index pages when `dataset_urls=()` (the default). Supply explicit
`dataset_urls` only when you need to pin a known archive list. Automatic
discovery requires both date bounds. The index-page response and each ZIP are
retained as separate provenance records. Each source config retains its own
date/form/result limits; `bundle.source_scopes` records configured limits,
collected counts, source URLs and whether the period archives were discovered
automatically.

The collection is deliberately sequential to respect SEC pacing. Its dataset
auto-discovery fails early when a DERA source has empty `dataset_urls` but
missing date bounds; pass explicit official ZIP URLs to bypass discovery. Every raw
collection remains on the bundle, with its source URLs, SHA-256 fingerprints,
retrieval timestamps, parse warnings and configured limits. An empty source,
bounded result, unavailable data period or parser truncation is surfaced as a
gap or warning—not as proof that no SEC disclosure exists.

Form 13F is optional because it requires a caller-supplied CUSIP crosswalk.
Its rows are manager-reported positions filtered by those CUSIPs; they do not
prove that the CUSIPs map to the issuer or that the manager is a beneficial
owner. Schedule 13D/G hits are also cross-filer candidates until each original
filing's subject issuer, security class and reporting-person disclosures are
reviewed.

### Dimensional fact inventory

`inventory_inline_dimensional_facts` creates a source-preserving inventory of
Inline XBRL facts whose contexts contain explicit or typed dimensions. It
retains concept, context ID, unit reference, raw and parsed value, nil status,
period and every axis/member pair. It does not decide which dimensions
represent reportable segments, nor aggregate, reconcile or rank segment
disclosures. This is a discovery and review aid; dimensional relationships,
filing labels and segment reporting policies still require interpretation.

### SEC fact period-length classification

The SEC preprocessing layer exposes `classify_sec_fact_period` to distinguish
instant facts from duration facts and to label broad calendar-span bands:
quarter-length, half-year-length, nine-month-length, annual-length, or other.
It preserves the exact start/end dates and inclusive day count. These labels
are duration diagnostics, not fiscal-period conclusions: they do not
distinguish a discrete quarter from a year-to-date duration, infer a fiscal
calendar, or establish comparability across issuers. Downstream calculations
must still match exact periods and inspect the filing's fiscal-year/period
metadata before deriving or comparing quarterly values.

### SEC fact version history and revision candidates

`index_sec_fact_version_history` preserves Company Facts observations with
their accession, filing date, form, concept, unit, and exact reporting period.
It groups only observations with the same issuer, taxonomy, tag, unit, start
and end dates, then flags changed values across distinct filing accessions as
revision candidates. Same-accession disagreements remain separate observations
and are not classified as cross-filing revisions. Observations missing an
accession or filing date are excluded from temporal comparison with an explicit
warning; they are not assigned a synthetic filing order.

A revision candidate is a mechanical value-change signal, not a conclusion
that the issuer formally restated its accounts. The index does not select an
authoritative filing, infer materiality, or distinguish a restatement from a
comparative recast. Those determinations remain analyst-reviewed.

### Dimensional fact and taxonomy assessment

`assess_dimensional_facts_against_taxonomy` compares the expanded or lexical
QName of each Inline XBRL dimension with the filing's parsed dimensional
relationship sets. For explicit dimensions it checks whether the member appears
in the taxonomy domain-member tree and retains the member's `usable` flag.
Typed dimensions are matched structurally but their typed content is not
interpreted. The assessment retains the fact context, exact period, matching
primary items, hypercubes, roles, completeness flags, warnings, and available
taxonomy source URLs.

A missing axis/member is not automatically an accounting error: QName
resolution and incomplete DTS relationships can prevent a match. The output
does not label a dimension as a business segment, geography, product, or
operating unit; it does not aggregate facts, decide reportability, or infer
business mix. Those remain analyst-reviewed.


### Discrete-quarter arithmetic candidates

`derive_sec_discrete_quarter_candidates` creates arithmetic review candidates
from adjacent year-to-date Company Facts periods: Q2 YTD less Q1 YTD, Q3 YTD
less Q2 YTD, and FY less Q3 YTD. Pairing requires an exact issuer, taxonomy,
concept tag, unit, fiscal year and period-start match, expected duration
bands, compatible 10-Q/10-K filing forms, and increasing filing dates.

Every eligible accession pairing is retained with both original `SecFact`
records, filing accessions, filing dates, YTD amounts and the derived amount.
If different eligible pairings produce different amounts, all are marked
`conflicting_candidates`; no filing version is selected. Q1 is not derived
because it is already the first reported quarter. Instant facts, irregular
duration bands, missing provenance, mismatched starts, units, tags, issuers or
fiscal years are not subtracted.

These are arithmetic candidates, not verified discrete-quarter disclosures.
The function does not convert currencies or units, infer fiscal periods from
calendar dates, resolve amendments, or determine whether the issuer's
comparative YTD disclosures are accounting-comparable. A missing candidate is
not evidence that quarterly results were not reported. Review original filing
facts and amendments before using a derived amount in earnings-power
normalization or valuation.

### Capex versus depreciation diagnostics

`assess_sec_capex_reinvestment` pairs reported US-GAAP capital expenditure
and depreciation/amortization observations only when issuer, unit, period
start/end and accession match exactly. It preserves the underlying facts and
reports the absolute capex-to-depreciation ratio as a historical diagnostic.
Conflicting same-context values remain visible as unresolved candidates.

This comparison is not an estimate of maintenance capital expenditure.
Depreciation is an accounting allocation, not a replacement-cost appraisal;
reported capex can include maintenance, expansion, acquisitions or other
investment, and a single period ratio does not distinguish them. No
annualization, unit conversion, amendment selection, maintenance/growth split
or valuation adjustment is performed. Missing counterpart facts are not zero.
Use the diagnostic to direct filing and operating research, not as an input to
owner earnings without analyst assessment.

### Custom-taxonomy unusual-item discovery

The unusual-item review can now use each fact's filing accession to consult the parsed taxonomy DTS. A custom concept is surfaced only when its local concept name is unique within that accession's parsed taxonomy and an English taxonomy label matches a narrow impairment, restructuring, litigation/settlement, asset-disposal, debt-extinguishment, acquisition-cost, or discontinued-operations phrase. The lead retains the original fact, concept QName, matched label, and taxonomy source URL. This is discovery evidence only: labels can be broad or context-dependent, and the system does not decide recurrence, cash/non-cash treatment, materiality, tax effects, or whether an adjustment belongs in normalized earnings. Missing taxonomy or labels do not imply that unusual items are absent.

### Custom taxonomy Greenwald metric discovery

`map_sec_greenwald_metric_candidates` continues to require exact
taxonomy/tag entries for an explicit metric mapping. For otherwise-unmapped
facts, the review may additionally emit discovery-only leads when an
accession-matched taxonomy contains one unique concept QName and an English
label matches a narrow metric phrase. The lead retains the original fact,
QName, label, label-source URL and instant/duration context. Ambiguous concepts
and labels that match multiple metric families are not proposed.

These leads do not change the fact's `unmapped` status, create a
canonical mapping, rank competing facts, or authorize a valuation input.
Analysts must inspect the concept definition, period type, dimensions, unit,
context and filing presentation before adding an explicit mapping. A missing
lead is not evidence that the metric is absent.
### Extension-axis taxonomy label evidence

Segment disclosure candidates retain exact-QName taxonomy labels for both the
observed axis and member when the accession-matched DTS is supplied. This is
useful discovery evidence for issuer-specific dimensions that cannot be
classified by the small exact US-GAAP axis registry. The original label role,
language, text and source URL remain attached.

An extension axis remains `unclassified_dimension` even when its label
contains words such as "operating segments" or "geography". Labels do not
establish reportable-segment status, economic meaning, aggregation eligibility,
or a business archetype. Typed dimensions and unresolved taxonomy membership
remain subject to the existing warnings and analyst review.


### Asset reproduction-cost disclosure leads

The asset/claims table discovery index also flags tables whose captions,
summaries or cells contain narrow replacement-cost phrases such as
"replacement cost", "reproduction cost" or "cost to replace". These are
source-preserving research leads only. They do not establish that the disclosed
amount is current, comparable, complete, economically reproducible or an
appropriate reproduction-value estimate. The reviewer must inspect the
original filing, asset scope, valuation date, measurement basis, condition,
obsolescence, capacity and omitted intangible/network assets. No amount is
annualized, adjusted or promoted into a valuation input automatically.


### Narrative unusual-item discovery

The Greenwald review bundle scans extracted filing narrative sections for
narrow phrases associated with impairment, restructuring, litigation or
settlement, asset disposals, debt extinguishment, acquisition costs and
discontinued operations. Each lead retains the original section, accession,
section locator, matched phrases, bounded text excerpt, source URL and source
hash.

These are discovery-only leads. A phrase may describe recurring operating
costs, a risk, a future possibility or historical context rather than a
current-period unusual expense. The scanner does not decide recurrence,
materiality, cash/noncash treatment, tax effects or whether earnings should be
adjusted. No matching phrase is not evidence that no unusual item exists.


### Narrative capex-intent discovery

The SEC narrative review can separately flag explicit phrases such as
"maintenance capital expenditures", "sustaining capital expenditures",
"growth capex", "expansion capital expenditures" and "replacement capital
expenditures". Each lead retains the original filing section, accession,
source URL/hash, matched source phrases and bounded line-located excerpt.

These phrases are not a maintenance/growth classification. Management labels
may be incomplete, forward-looking, promotional or inconsistent with actual
cash expenditure. Reviewers should reconcile the disclosure with cash-flow
statements, PP&E and intangible-asset roll-forwards, capacity changes,
acquisitions, disposals and the full filing. The scanner makes no owner-earnings
adjustment; no matches are not evidence of no maintenance or growth spending.
