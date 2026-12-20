# SEC EDGAR ingestion

QuantMind can collect public SEC filing metadata, standardized XBRL Company Facts, and bounded extracts of primary filing documents without an API key or paid data provider.

## Structured filing data

```python
import asyncio
from datetime import date

from quantmind.configs import SecFinancialsCfg
from quantmind.flows import collect_sec_financials

async def main():
    cfg = SecFinancialsCfg(
        user_agent="QuantMind research contact@example.org",
        start_date=date(2020, 1, 1),
    )
    result = await collect_sec_financials("AAPL", cfg=cfg)
    print(result.issuer, len(result.filings), len(result.facts))
    for metric, fact in result.normalized:
        print(metric, fact.value, fact.unit, fact.end, fact.accession_number)

asyncio.run(main())
```

## Financial Statement and Notes data sets

The SEC publishes period ZIP archives containing eight tab-delimited tables:
SUB (submission metadata), NUM (numeric facts), TXT (non-numeric tagged text),
TAG (standard and custom tag definitions), DIM (dimensional qualifiers), REN
(rendering order), PRE (presentation and line-item order), and CAL (calculation
relationships). The parser retains the source columns and values as strings,
joins the related tables by accession, tag/version and dimension hash, and
filters the SUB table to the requested issuer, forms and filing-date range.
See the SEC's [Financial Statement and Notes data-set specification](https://www.sec.gov/files/aqfsn_1.pdf)
and [download page](https://www.sec.gov/data-research/sec-markets-data/financial-statement-notes-data-sets).

The archive is much larger than the JSON APIs. Configure the exact archive
URLs to ingest; the flow does not silently download every historical period or
assume that a particular archive is the latest. For example, the following
uses the November 2026 period archive:

```python
import asyncio
from datetime import date

from quantmind.configs import SecFinancialStatementNotesCfg
from quantmind.flows import collect_sec_financial_statement_notes

async def main():
    cfg = SecFinancialStatementNotesCfg(
        user_agent="QuantMind research contact@example.org",
        dataset_urls=(
            "https://www.sec.gov/files/dera/data/"
            "financial-statement-notes-data-sets/2026_11_notes.zip",
        ),
        forms=("10-K", "10-K/A", "10-Q", "10-Q/A"),
        start_date=date(2020, 1, 1),
        max_dataset_bytes=800_000_000,
        max_rows_per_table=250_000,
    )
    result = await collect_sec_financial_statement_notes("AAPL", cfg=cfg)
    for dataset in result.datasets:
        print(dataset.source.url, dataset.accession_count)
        numeric = dataset.table("num")
        if numeric is not None:
            for row in numeric.rows:
                print(
                    row.get("adsh"),
                    row.get("tag"),
                    row.get("ddate"),
                    row.get("uom"),
                    row.get("dimh"),
                    row.get("value"),
                )
    for warning in result.warnings:
        print("WARNING:", warning)

asyncio.run(main())
```

Downloads are streamed to a temporary binary file on disk, hashed as received,
and bounded by `max_dataset_bytes`. ZIP entry count
and total uncompressed bytes are independently bounded. Selected rows are
bounded per table by `max_rows_per_table`; every table reports whether its
selected rows were truncated. Add multiple period URLs to the same config to
build a longer history. Repeated accessions across periods are retained and
reported as warnings rather than silently deduplicated.

The SEC describes these data as "as filed" extracts, but they are
not lossless copies of the underlying XBRL. In particular:

- NUM `value` is rounded to four digits after the decimal point; `ddate`
  is rounded to month-end and `qtrs` to a whole quarter. `iprx` identifies
  alternative facts sharing the same primary key; the SEC generally prioritizes
  `iprx=1`, but retains other values.
- TXT `value` has whitespace normalized, markup removed from escaped text
  blocks, and is truncated to 2,048 bytes. TXT footnotes are truncated to
  512 characters.
- DIM `segments` is truncated to 1,024 characters when necessary; `segt`
  indicates that truncation occurred.
- The data sets may contain redundant or inconsistent as-filed submissions,
  including amendments, and the SEC does not guarantee their accuracy or
  completeness.

This importer preserves the data-set fields and lexical values it receives;
it does not apply additional unit conversion, rounding, restatement, repair,
or interpretation. The source ZIP therefore improves the breadth of data
available compared with Company Facts, but is not a full-fidelity replacement
for the original filing or Inline XBRL. For calculations where the lost
precision or original contexts matter, use the existing filing/Inline XBRL
and native XBRL collectors as well. Missing table files and row-limit
truncation are surfaced as warnings. Review the source filing and exhibits
before treating an extracted observation as an accounting conclusion.

See the SEC's
[Financial Statement and Notes data-set specification](https://www.sec.gov/files/aqfsn_1.pdf)
for the field-level processing rules.

## Global ownership data sets

The SEC also publishes two period-based data sets that cannot be collected
reliably by querying only the operating company's submissions history.

### Insider Transactions (Forms 3, 4 and 5)

The quarterly Insider Transactions data set contains eight tab-delimited UTF-8
tables: SUBMISSION, REPORTINGOWNER, NONDERIV_TRANS, NONDERIV_HOLDING,
DERIV_TRANS, DERIV_HOLDING, FOOTNOTES and OWNER_SIGNATURE. The SUBMISSION
table includes `ISSUERCIK`, `ISSUERNAME`, `ISSUERTRADINGSYMBOL` and
`DOCUMENT_TYPE`; the remaining tables join by `ACCESSION_NUMBER` (with
additional row keys where documented). The parser filters the global
submission table to the requested issuer CIK, filing forms and filing-date
range, then retains all related table rows for those accessions.

The data set covers Forms 3, 3/A, 4, 4/A, 5 and 5/A. It is published quarterly.
For example, the SEC's September 2026 period archive is:

`https://www.sec.gov/files/datastandardsinnovation/data/insider-transactions-data-sets/2026q3_form345.zip`

```python
import asyncio
from datetime import date

from quantmind.configs import SecInsiderTransactionsCfg
from quantmind.flows import collect_sec_insider_transactions

async def main():
    cfg = SecInsiderTransactionsCfg(
        user_agent="QuantMind research contact@example.org",
        dataset_urls=(
            "https://www.sec.gov/files/datastandardsinnovation/data/"
            "insider-transactions-data-sets/2026q3_form345.zip",
        ),
        forms=("3", "3/A", "4", "4/A", "5", "5/A"),
        start_date=date(2020, 1, 1),
    )
    result = await collect_sec_insider_transactions("AAPL", cfg=cfg)
    for dataset in result.datasets:
        print(dataset.source.url, dataset.accession_count)
        submissions = dataset.table("submission")
        transactions = dataset.table("nonderiv_trans")
        owners = dataset.table("reportingowner")
        if submissions is not None:
            for submission in submissions.rows:
                print(
                    submission.get("accession_number"),
                    submission.get("filing_date"),
                    submission.get("document_type"),
                    submission.get("issuertradingsymbol"),
                )
        if transactions is not None:
            for transaction in transactions.rows:
                print(
                    transaction.get("accession_number"),
                    transaction.get("trans_date"),
                    transaction.get("trans_code"),
                    transaction.get("trans_shares"),
                    transaction.get("trans_pricepershare"),
                )
        if owners is not None:
            for owner in owners.rows:
                print(
                    owner.get("accession_number"),
                    owner.get("rptownername"),
                    owner.get("rptowner_relationship"),
                )
    for warning in result.warnings:
        print("WARNING:", warning)

asyncio.run(main())
```

The `AFF10B5ONE` field was added to the 2023-2025 source archives in July
2025; the parser preserves additional columns as supplied, so that schema
extension does not require a parser release. Values are retained as source
strings. Amendments remain separate submissions and are not silently
consolidated with the original Form 3/4/5. This is a structured extract of the
XML ownership forms, not all filing metadata or a substitute for reviewing
the filing and footnotes.

### Institutional holdings (Form 13F)

Form 13F archives contain seven tab-delimited UTF-8 tables: SUBMISSION,
COVERPAGE, OTHERMANAGER, SIGNATURE, SUMMARYPAGE, OTHERMANAGER2 and INFOTABLE.
The information table is keyed by `ACCESSION_NUMBER` and `INFOTABLE_SK`;
each holding row includes `NAMEOFISSUER`, `TITLEOFCLASS`, `CUSIP`,
`VALUE`, `SSHPRNAMT`, investment discretion and voting-authority fields.
The SEC defines `VALUE` in thousands of dollars (`x $1,000`); the collector
leaves it as the original source string rather than multiplying or coercing it.

Form 13F is submitted by institutional investment managers. The CIK in
SUBMISSION is the filing manager's CIK, not the issuer CIK for every security
listed in INFOTABLE. Supply the target security's nine-character CUSIP (or
multiple CUSIPs for multiple share classes); QuantMind does not guess the
CUSIP from a ticker or company name. The caller must obtain that mapping from
a trusted security master or another verified source.

The current SEC page's latest period is September-November 2026. Its archive
URL is:

`https://www.sec.gov/files/datastandardsinnovation/data/form-13f-data-sets/01sep2026-30nov2026_form13f.zip`

```python
import asyncio
from datetime import date

from quantmind.configs import SecForm13FCfg
from quantmind.flows import collect_sec_form13f_holdings

async def main():
    cfg = SecForm13FCfg(
        user_agent="QuantMind research contact@example.org",
        dataset_urls=(
            "https://www.sec.gov/files/datastandardsinnovation/data/"
            "form-13f-data-sets/01sep2026-30nov2026_form13f.zip",
        ),
        forms=("13F-HR", "13F-HR/A"),
        start_date=date(2026, 1, 1),
    )
    result = await collect_sec_form13f_holdings(("037833100",), cfg=cfg)
    for dataset in result.datasets:
        print(dataset.source.url, dataset.accession_count)
        submissions = dataset.table("submission")
        coverpages = dataset.table("coverpage")
        holdings = dataset.table("infotable")
        if submissions is not None and coverpages is not None:
            print("Filing periods and reporting managers:")
            for submission in submissions.rows:
                print(
                    submission.get("accession_number"),
                    submission.get("filing_date"),
                    submission.get("periodofreport"),
                )
            for coverpage in coverpages.rows:
                print(
                    coverpage.get("accession_number"),
                    coverpage.get("filingmanager_name"),
                )
        if holdings is not None:
            for holding in holdings.rows:
                print(
                    holding.get("accession_number"),
                    holding.get("nameofissuer"),
                    holding.get("titleofclass"),
                    holding.get("cusip"),
                    holding.get("value"),
                    holding.get("sshprnamt"),
                    holding.get("putcall"),
                    holding.get("investmentdiscretion"),
                )
    for warning in result.warnings:
        print("WARNING:", warning)

asyncio.run(main())
```

The current quarterly windows include the prior three months following
February, May, August and November; the `PERIODOFREPORT` field is the holdings
date, while `FILING_DATE` is when the manager submitted the report. The
quarterly data therefore describe historical, reported holdings—not
real-time positions. Form 13F only covers reportable 13(f) securities and is
not a complete statement of a manager's portfolio; filings and amendments
can be redundant or inconsistent. Review the manager's source filing before
drawing conclusions about ownership.

### Shared archive handling

Both flows require explicit SEC ZIP URLs. They do not auto-discover or
download every historical quarter. Multiple period URLs can be supplied to
build a longer history. Downloads are streamed to disk, hashed, and bounded by
`max_dataset_bytes`; ZIP entry count, total uncompressed bytes and selected
rows per table have separate limits. Tables retain original field names
(lowercased for access) and string values. Missing optional tables and row
truncation are surfaced as warnings. No rows from amendments are silently
deduplicated or consolidated.

## Greenwald research-input index

The Financial Statement and Notes parser retains the raw SEC tables. For a
query-friendly evidence layer, use
`index_sec_financial_statement_notes(collection)` from
`quantmind.preprocess`. It joins NUM and TXT observations to their SUB filing
record, TAG definition and DIM segments. Each record keeps its source lexical
value, tag/version, custom-taxonomy flag, label/description, units, reporting
period, dimensions, archive URL and SHA-256. Broad topic labels are discovery
hints only; they do not decide whether a fact is economically relevant or
calculate a Greenwald valuation. Unclassified facts are retained. See the
[Greenwald research-input guide](greenwald_research_inputs.md) and runnable
[research-input example](../examples/flows/sec_financial_statement_research_inputs.py).

## Narrative section evidence for Greenwald research

Use `index_sec_filing_narratives` on either `SecFilingDocuments` or
`SecFilingArchiveCollection` to create source-linked sections from the SEC
primary documents and readable filing exhibits. It recognizes Markdown
headings, SEC Item/Part headings and common proxy headings. Each section
retains the accession, form, dates, filename, heading path, complete extracted
text, 1-based line range in the extracted text, source URL and SHA-256.

Discovery topics help locate business/competition, assets/operations,
segments/customers, growth, operating performance, reinvestment, debt/liquidity,
risk, legal, governance, compensation, ownership, environment and current-report
events. Topics are keyword-based retrieval hints; the full text and unmatched
sections are preserved. No AI summary or valuation calculation is performed.
See the [narrative evidence guide](greenwald_narrative_evidence.md) and
[runnable example](../examples/flows/sec_filing_narrative_index.py).

## Primary filing-document extraction

Use `collect_sec_filing_documents` to fetch and extract the original primary filing documents linked from SEC submissions. It does not retrieve the Company Facts JSON, so it is a separate, smaller operation.

```python
import asyncio
from datetime import date

from quantmind.configs import SecFilingDocumentsCfg
from quantmind.flows import collect_sec_filing_documents

async def main():
    cfg = SecFilingDocumentsCfg(
        user_agent="QuantMind research contact@example.org",
        forms=("10-K", "10-K/A"),
        start_date=date(2020, 1, 1),
        max_documents=2,
    )
    result = await collect_sec_filing_documents("AAPL", cfg=cfg)
    for document in result.documents:
        print(
            document.filing.form,
            document.filing.filing_date,
            len(document.content),
            document.source.sha256,
        )
        print(document.content[:2_000])

asyncio.run(main())
```

The flow fetches at most `max_documents` primary documents (default 3, maximum 25). It accepts SEC-hosted HTML/XHTML, text, and XML responses. HTML is converted to Markdown using the existing HTML extractor with table extraction enabled where possible. Text/XML is retained as decoded text. Each document carries a `SecSource` whose SHA-256 is calculated over the original response bytes, before extraction.

The per-document byte limit defaults to 30 MB. Requests use the configured contact-bearing SEC User-Agent and the shared minimum request interval. Only URLs derived from SEC filing metadata are fetched; redirects outside `sec.gov` are rejected.

## Inline XBRL fact and context extraction

Use `collect_sec_inline_xbrl` when you need the facts tagged inside the filing itself, including custom concepts and dimensional contexts that are not exposed by the SEC Company Facts API.

```python
import asyncio
from datetime import date

from quantmind.configs import SecInlineXbrlCfg
from quantmind.flows import collect_sec_inline_xbrl

async def main():
    cfg = SecInlineXbrlCfg(
        user_agent="QuantMind research contact@example.org",
        forms=("10-K", "10-Q", "10-K/A", "10-Q/A"),
        start_date=date(2023, 1, 1),
        max_documents=1,
    )
    result = await collect_sec_inline_xbrl("AAPL", cfg=cfg)
    for document in result.documents:
        data = document.data
        print(document.filing.form, document.source.sha256)
        print(len(data.facts), len(data.contexts), len(data.units))
        for fact in data.facts:
            print(
                fact.name,
                fact.raw_value,
                fact.decimal_value,
                fact.context_ref,
                fact.unit_ref,
            )
        for context in data.contexts:
            print(
                context.entity_identifier,
                context.period_start,
                context.period_end,
                context.period_instant,
                context.dimensions,
            )

asyncio.run(main())
```

Each document result retains the filing, original SEC source URL and SHA-256, extracted facts, contexts, units, footnotes, fact relationships, tuple declarations and parser warnings. Facts preserve the taxonomy-qualified concept name, raw lexical value, context and unit references, decimals/precision, scale, sign, transformation format, nil/hidden state, continuation reference, tuple reference/order, target and legacy footnote references. Contexts preserve entity identifiers, instant/duration periods, explicit dimensions and typed dimension values. Compound units retain numerator and denominator measures. Inline XBRL footnotes preserve their ID, content (including continuation chains), role, language, title and namespaced attributes. Inline XBRL 1.1 relationships preserve source/target IDs, arcrole, link role, order and endpoint resolution; tuples retain their `tupleID`, display order and associated member IDs. For older XBRL 2.1-style `link:footnoteLink` blocks embedded in the document, the parser also preserves fact locators, footnote resources (including language variants), link/arc roles, ordering, original attributes and fact-to-footnote `footnoteArc` relationships. Missing locator or resource labels are reported as unresolved endpoints.

Decimal conversion is deliberately conservative. Plain decimal strings and the common `numdotdecimal` / `numcommadecimal` Inline XBRL transformations are supported, along with scale and sign. Unsupported transformation formats remain available in `raw_value` and `format`; they are not guessed or coerced. Fractions are retained as numerator/denominator text and converted only when both parts are simple decimal values.

The default `max_documents` is 1 (maximum 10) to keep this deeper extraction bounded. The per-document byte limit defaults to 30 MB. Relationship endpoint, continuation and tuple-reference warnings expose unresolved links, missing continuation IDs and cycles. The extraction follows the [Inline XBRL 1.1 Recommendation, with errata through 14 July 2026](https://www.xbrl.org/Specification/inlineXBRL-part1/REC-2013-11-18+errata-2026-07-14/inlineXBRL-part1-REC-2013-11-18+corrected-errata-2026-07-14.html) for `ix:footnote`, `ix:relationship` and tuple references. Legacy `link:footnoteLink` extraction follows the [XBRL 2.1 footnote model](https://www.xbrl.org/specification/xbrl-recommendation-2003-12-31.pdf#page=70), which connects fact locators and footnote resources through `footnoteArc` relationships. It is still an extraction layer, not a full XBRL processor: it does not validate every Inline XBRL document-set constraint, resolve taxonomy schemas/linkbases, validate dimensional relationships, evaluate calculation/presentation networks, apply the entire transformation registry, or infer accounting meaning. Source hashes refer to the original filing bytes, not the extracted representation.

## XBRL taxonomy and DTS extraction

Use `collect_sec_taxonomy` to collect the filing's entry-point schemas and
discover a bounded taxonomy dependency set (DTS). In addition to extension
schemas and local linkbases, the resolver follows schema imports/includes,
linkbase references, locators, and role/arcrole references.

```python
import asyncio
from datetime import date

from quantmind.configs import SecTaxonomyCfg
from quantmind.flows import collect_sec_taxonomy

async def main():
    cfg = SecTaxonomyCfg(
        user_agent="QuantMind research contact@example.org",
        start_date=date(2023, 1, 1),
        max_documents=1,
        max_taxonomy_documents=50,
        max_taxonomy_document_bytes=15_000_000,
        max_taxonomy_total_bytes=100_000_000,
    )
    result = await collect_sec_taxonomy("AAPL", cfg=cfg)
    for filing in result.documents:
        data = filing.data
        print(
            filing.filing.form,
            len(data.entry_schema_urls),
            len(data.schema_urls),
            len(data.linkbase_urls),
            len(data.concepts),
            len(data.relationships),
            len(data.labels),
        )
        print("Unresolved DTS references:", len(data.unresolved_references))
        print(
            "Role/arcrole/reference resources:",
            len(data.role_definitions),
            len(data.arcrole_definitions),
            len(data.references),
        )
        for network in data.relationship_networks:
            print(
                network.network,
                network.link_role,
                network.arcrole,
                "roots=", network.roots,
                "cycles=", network.cycles,
            )
        for reference in data.references:
            print(reference.concept_qname, reference.parts)
        for dimensional_set in data.dimensional_relationship_sets:
            print(
                dimensional_set.primary_item_qname,
                dimensional_set.hypercube_qname,
                dimensional_set.complete,
                dimensional_set.dimensions,
            )

asyncio.run(main())
```

The parser extracts global XML Schema concept declarations (expanded QName,
type, substitution group, period type, balance, abstract, nillable and typed
domain reference). It retains source URLs and SHA-256 hashes for every
retrieved document. Schema and linkbase URLs are resolved relative to the
document containing each reference.

The standard-taxonomy fetch allowlist is intentionally narrow. It permits
SEC Archives files in the filing's own accession directory, selected FASB
taxonomy roots (`us-gaap`, `srt`, `dqcrules`), selected SEC taxonomy families
(`dei`, `country`, `currency`, `exch`, `naics`, `sic`, `stpr`, `rr`),
and selected XBRL International/IFRS standard roots. HTTP standard-taxonomy
references are upgraded to HTTPS. Other hosts and paths are reported as
unresolved and are never requested. Redirects are checked against the
original trusted host scope.

Retrieval defaults are 50 taxonomy documents (maximum 100), 15 MB per
document (maximum 25 MB), and 100 MB aggregate taxonomy bytes (maximum
150 MB). The primary filing has its own document byte limit. Requests retain
the configured SEC User-Agent and minimum request pacing. XML DTD/entity
declarations are rejected. Cycles and duplicate document references are
bounded by canonical URL tracking; excessive reference fan-out, document
count, or bytes are reported as unresolved.

Presentation, calculation, definition and generic XLink arcs retain their
role, arcrole, endpoint hrefs/QNames, order, weight, preferred label and
original attributes. The collector recognizes XLink extended links, locators,
resources and arcs even when a generic link uses a custom XML namespace. It
builds role-qualified relationship networks with
effective arcs after priority/prohibition handling, root concepts, and detected
directed cycles. Calculation weights and presentation order remain attached
to their original arcs. XSD `roleType` and `arcroleType` declarations preserve
their URI, definition, `usedOn` values and `cyclesAllowed` metadata.
Reference linkbases preserve concept links and each reference part (such as
standard, section, paragraph or clause) with its source role and language.
The dimensional relationship-set builder follows `all` and `notAll`,
hypercube-dimension, dimension-domain, domain-member and dimension-default
arcs, including `targetRole` transitions. It reports explicit/typed
dimensions, domain members, usability, defaults, open/closed status, and
traversal warnings. These are extracted relationship structures, not a
calculation consistency or accounting validation result.

This is still not a conformant XBRL processor or full taxonomy validator. It
does not apply taxonomy-package URL remapping, validate all XML Schema
constructs or every `usedOn`/role constraint, perform all XBRL 2.1 /
Dimensions constraint checks, evaluate calculation values against reported
facts, or infer accounting meaning. Large taxonomies can exceed the configured
document or byte limits; in that case the returned data contains unresolved
references and warnings rather than implying that the full DTS was loaded.

For the discovery model, see the [XBRL 2.1 DTS rules](https://www.xbrl.org/Specification/XBRL-2.1/REC-2003-12-31/XBRL-2.1-REC-2003-12-31+corrected-errata-2013-02-20.html) and the [XBRL Dimensions specification](https://specifications.xbrl.org/work-product-index-group-dimensions-dimensions.html). The [SEC standard-taxonomy listing](https://www.sec.gov/files/info/edgar/edgartaxonomies.shtml) and [FASB 2026 taxonomy technical guide](https://xbrl.fasb.org/resources/annualrelease/2026/GAAP_Financial_Reporting_Taxonomy_and_Data_Quality_Committee_Rules_Taxonomy_Technical_Guide.pdf) describe supported standard files and the size/structure of current taxonomy releases.

## Full filing accession archive and exhibit extraction

Use `collect_sec_filing_archive` when you need more than the primary report.
It reads the SEC accession-folder `index.json` manifest and inventories the
individual documents filed with that accession, including exhibits, complete
submission text, XBRL ZIP packages, and spreadsheet renderings when present.

```python
import asyncio
from datetime import date

from quantmind.configs import SecFilingArchiveCfg
from quantmind.flows import collect_sec_filing_archive

async def main():
    cfg = SecFilingArchiveCfg(
        user_agent="QuantMind research contact@example.org",
        start_date=date(2023, 1, 1),
        max_documents=1,
        max_artifacts=250,
        max_artifact_bytes=30_000_000,
        max_total_artifact_bytes=200_000_000,
    )
    result = await collect_sec_filing_archive("AAPL", cfg=cfg)
    for archive in result.documents:
        print(
            archive.filing.accession_number,
            archive.listed_file_count,
            archive.downloaded_bytes,
        )
        for artifact in archive.artifacts:
            print(
                artifact.filename,
                artifact.extraction_status,
                artifact.source.sha256 if artifact.source else None,
            )
            print(artifact.content[:2_000])

asyncio.run(main())
```

The accession manifest is fetched directly from the matching SEC Archives
folder. Every file URL is validated against that exact folder, and every
redirect is checked before following it. The primary document, complete
submission text, XBRL ZIP and financial-report spreadsheet receive retrieval
priority; remaining exhibits and supporting files are then processed in
filename order. Each downloaded artifact retains the filing identity, source
URL, retrieval timestamp and SHA-256 of the original bytes.

HTML/XHTML is converted to Markdown, PDFs use the existing page-aware PDF
text extractor, text/XML/CSV/JSON/SGML files remain text, XLSX files are
converted into sheet/cell text with formulas preserved, DOCX/PPTX files retain
readable document/slide text, and ZIP packages are expanded in memory to extract readable text/XML/XBRL and spreadsheet members.
Binary images and other unsupported formats remain in the inventory with
their original source hash and a `metadata_only_binary` extraction status;
they are not represented as extracted text. The exact downloaded bytes are
also retained by default on each artifact (`raw_content`); set
`retain_raw_content=False` to return only extracted text and provenance when
memory use matters.

The default run selects one filing, up to 250 artifacts, 30 MB per artifact
and 200 MB aggregate downloaded bytes. Nested ZIP/XLSX expansion is separately
limited by archive entry count and uncompressed bytes. Entries skipped by
these limits, failed requests, and extraction failures remain visible in the
result with status/error details and warnings. Increase limits deliberately
for large accessions; do not treat a bounded run as evidence that every file
was downloaded. The SEC directory manifest lists the accession's files, while
the [SEC EDGAR access guide](https://www.sec.gov/search-filings/edgar-search-assistance/accessing-edgar-data)
describes the archive directory structure and complete-submission text files.

## Calculation relationship diagnostics

The taxonomy parser builds effective, role-qualified calculation networks and
retains each summation-item weight. The optional
`check_inline_calculations(taxonomy, inline_document.data)` and
`check_instance_calculations(taxonomy, instance_document.data)` helpers
compare a reported parent fact with the weighted sum of its child facts.

Facts are matched only when their entity, period and dimensional context
signatures agree and their unit signatures agree. Unit measure lists are
canonicalized independent of source ordering. Inline XBRL concept names,
dimension axes/members and unit measures are namespace-expanded before
matching, so equivalent prefixes do not produce false mismatches. The
calculation collector accepts both the XBRL 2.1 summation-item arcrole URI
and the current XBRL 2023 URI. The check applies positive and negative
calculation weights. It computes a rounding interval from
`decimals`, or from `precision` when decimals are absent and the fact value
is non-zero. The total tolerance combines the parent interval with each
absolute-weighted child interval. A result is `consistent`,
`inconsistent`, or explicitly diagnostic when facts are nil, missing,
duplicated, use incompatible units, have unresolved relationships/aspects or
lack usable accuracy metadata. Duplicate matching facts are reported as
`ambiguous_child_facts`; unresolved calculation arcs are
`indeterminate_relationships` rather than being treated as zero-valued
children.

Example:

```python
from quantmind.preprocess import check_inline_calculations

taxonomy = taxonomy_result.documents[0].data
inline_data = inline_document.data
analysis = check_inline_calculations(taxonomy, inline_data)
for network in analysis.networks:
    for check in network.checks:
        print(
            check.status,
            check.parent_fact_key,
            check.reported_value,
            check.expected_value,
            check.tolerance,
        )
```

These are diagnostic calculations over the facts and arcs successfully
extracted from the filing. They are not a complete XBRL 2.1 / Calculation 1.1
validator: they do not establish all relationship-set equivalence/prohibition
rules beyond the effective taxonomy arcs already built, evaluate every XBRL
duplicate-fact rule, process all targetRole/role graph constraints, or replace
DTS/schema validation. Missing facts are not inferred, and no arithmetic
result is treated as an accounting interpretation.

## Inline XBRL transformation handling

Inline XBRL fact records preserve the source `format` QName and its resolved
namespace URI. Supported transformation namespaces are allowlisted; the parser
does not apply a rule merely because an unfamiliar namespace uses a familiar
local name. For every fact, `transformation_status` records whether the value
was transformed, was unformatted, was nil, or could not be processed because
the namespace/format/input/modifier was unresolved or unsupported.
`transformed_value` stores the normalized lexical representation and
`decimal_value` is populated only for numeric transformations. The original
`raw_value` is always retained.

The currently implemented subset includes common Registry 5 numeric,
fixed-value, Boolean and date formats, plus SEC-specific numeric-word, duration,
ballot-box, quarter-end date, exchange, state/province, country, EDGAR
jurisdiction-code and filer-category transformations. Duration conversions
produce ISO 8601 duration strings; fraction-like numeric values are converted
to `Decimal` only when an exact terminating representation is available.
Transformation warnings are aggregated in the parse result, and per-fact
warnings/statuses remain available for audit.

This is deliberately not advertised as a complete implementation of every
transformation in every historical registry release. The SEC also maintains
its own permitted registry list and filing-specific requirements. A
transformation namespace or rule not included in the supported set is left
unapplied rather than guessed. The upstream references are the
[XBRL Inline XBRL Transformation Registry 5](https://www.xbrl.org/Specification/inlineXBRL-transformationRegistry/REC-2022-02-16/inlineXBRL-transformationRegistry-REC-2022-02-16.html)
and the [SEC EDGAR Filer Manual](https://www.sec.gov/edgar/filer-information/current-edgar-filer-manual).

## Native XBRL 2.1 instance XML

The filing archive can contain native instance XML as a standalone
`.xml`/`.xbrl` file or inside an issuer's XBRL ZIP package. Use
`collect_sec_xbrl_instances` to parse these files independently from Inline
XBRL HTML.

```python
import asyncio
from datetime import date

from quantmind.configs import SecXbrlInstanceCfg
from quantmind.flows import collect_sec_xbrl_instances

async def main():
    cfg = SecXbrlInstanceCfg(
        user_agent="QuantMind research contact@example.org",
        start_date=date(2023, 1, 1),
        max_documents=1,
        max_instance_documents=100,
        max_artifacts=250,
        max_artifact_bytes=30_000_000,
        max_total_artifact_bytes=200_000_000,
    )
    result = await collect_sec_xbrl_instances("AAPL", cfg=cfg)
    for document in result.documents:
        data = document.data
        print(
            document.filename,
            len(data.facts),
            len(data.contexts),
            len(data.units),
        )
        for fact in data.facts:
            print(
                fact.concept_qname,
                fact.raw_value,
                fact.context_ref,
                fact.unit_ref,
            )

asyncio.run(main())
```

The parser preserves the instance namespace bindings, root attributes and
serialized XML for each fact, context and unit. Facts retain their concept
QName, raw lexical value, context/unit references, decimals/precision,
nil/language attributes and tuple parent. Decimal values are parsed without
binary floating point; fractions are converted only when the exact rational
has a terminating decimal representation. Tuple items and nested tuples
preserve their original child order. Contexts retain entity identifiers,
instant/duration/forever periods, explicit and typed dimensions in segment
and scenario, plus non-dimensional content. Units preserve simple measures
and compound numerator/denominator measures. The parser also extracts
schema/linkbase/role/arcrole references and XBRL 2.1 footnote links,
resources, locators and arcs.

When an instance is inside a ZIP, each safe `.xml`/`.xbrl` member is parsed
in memory under the configured entry-count and uncompressed-byte limits.
Path traversal and symbolic-link members are rejected. Each extracted member
gets its own SHA-256 source record and a reference to the original SEC ZIP
source. The total parsed instance count is independently bounded by
`max_instance_documents`. Taxonomy schemas and linkbases inside the ZIP are
not treated as instances; documents with a non-`xbrl` root are ignored.

This is source extraction, not schema/DTS validation. It does not resolve
taxonomy substitution groups to prove whether every tuple/item classification
is valid, apply all XML Schema datatypes, validate every XBRL 2.1 constraint,
run dimensional validation, evaluate calculations, or infer accounting
meaning. Unresolved contexts, units and footnote references are retained with
warnings. Original SEC bytes remain available through the archive artifacts.

## Additional filing types for Greenwald research

The `forms` setting accepts the following recognized SEC filing types in
addition to the annual and quarterly reports already supported:

- Current and foreign-issuer reports: `8-K`, `8-K/A`, `6-K`, `6-K/A`.
- Proxy materials: `DEF 14A`, `DEFA14A`, `DEFR14A`, `PRE 14A`,
  `PREC14A`, `PRER14A`.
- Section 16 ownership reports: `3`, `3/A`, `4`, `4/A`, `5`,
  `5/A`.
- Beneficial ownership schedules: `SC 13D`, `SC 13D/A`, `SC 13G`,
  `SC 13G/A`.
- Institutional holdings reports: `13F-HR`, `13F-HR/A`, `13F-NT`,
  `13F-NT/A`.
- Registration and prospectus filings: `S-1`, `S-3`, `S-3ASR`, `S-4`,
  `S-8`, `S-11`, `F-1`, `F-3`, `F-3ASR`, `F-4`, their supported
  amendments, `424B1`–`424B5`, `424B7`, `424B8` and `FWP`.
- Security-class registration and employee plans: `8-A`, `8-A/A`,
  `8-A12B`, `8-A12G`, `10-12B`, `10-12G`, `11-K` and amendments.
- Insider sale notices: Forms `144` and `144/A`.
- Tender offers, mergers and going-private transactions: `SC TO-T`,
  `SC TO-I`, `SC 14D9`, `SC 13E3`, `DEFM14A`, `DEFM14C`,
  `DEFC14A`, `DEFC14C`, `PREM14A`, `PREM14C`, `PREC14A`,
  `PREC14C`, `PRER14A` and `PRER14C`.

For example, retrieve a company's proxy and current reports from its own
submissions history with the existing archive collector:

```python
from quantmind.configs import SecFilingArchiveCfg
from quantmind.flows import collect_sec_filing_archive

cfg = SecFilingArchiveCfg(
    user_agent="QuantMind research contact@example.org",
    forms=("10-K", "10-Q", "8-K", "DEF 14A", "DEFA14A"),
    max_documents=10,
)
result = await collect_sec_filing_archive("AAPL", cfg=cfg)
```

The default form selection remains limited to `10-K`, `10-Q` and their
amendments so that standard financial-metric collection does not become
dominated by event or ownership filings. Use `SecFilingDocumentsCfg` or
`SecFilingArchiveCfg` for qualitative disclosures, and keep the selected
forms narrow enough to fit the configured document and archive bounds.
These additional forms are accepted by the collector configuration; they are
not all issuer-submitted or guaranteed to have Inline XBRL. For Forms 3/4/5,
13D/G, 13F and Form 144, the reporting person's or manager's CIK is often the
filer. Issuer-level discovery therefore requires a cross-filer search or the
appropriate SEC dataset, not just the issuer's submissions endpoint.

**Filer identity matters.** The submissions API returns filings made under
the CIK being queried. Proxy statements and current reports are generally
filed by the issuer, but Forms 3/4/5 and Schedules 13D/G are filed by the
reporting insider or beneficial owner, and Forms 13F-HR/13F-NT by the
institutional investment manager. Querying the operating company's CIK
therefore does not enumerate every insider transaction, activist filing or
institutional holding concerning that company. The SEC's separate
[Insider Transactions Data Sets](https://www.sec.gov/data-research/sec-markets-data/insider-transactions-data-sets)
and [Form 13F Data Sets](https://www.sec.gov/data-research/sec-markets-data/form-13f-data-sets)
are the appropriate issuer-independent starting points for those universes;
dedicated importers and issuer/security crosswalks are still future work.

## Data, provenance, and limitations

- Public endpoints: SEC ticker mapping, submissions JSON, Company Facts JSON and SEC Archives accession-folder artifacts (primary documents, exhibits and supporting files).
- Supply a descriptive User-Agent with a monitored contact email. The client paces requests at a minimum 100 ms interval; SEC fair-access guidance caps aggregate traffic at 10 requests/second.
- Company Facts values are parsed as `Decimal`; original taxonomy/tag, unit, duration/instant dates, accession, form, filed date, fiscal year/period and frame remain attached.
- Filing-document and filing-archive extraction preserve original source hashes, filing identity and source URLs. Extracted Markdown/text is a text representation, not a byte-for-byte representation of the original files.
- The HTML-to-Markdown extractor attempts to retain tables, but it is not the source of Inline XBRL facts. Use the separate Inline XBRL flow for tagged facts and contexts.
- Inline XBRL extraction preserves custom concept names and dimensional data. The separate taxonomy flow resolves a bounded DTS using SEC and standard-taxonomy references but does not perform full XBRL validation or accounting interpretation. Company Facts still does not contain every custom taxonomy fact or dimensional segment disclosure.
- No currency/unit conversion, inferred standalone-quarter derivation, or financial statement analysis is performed.

## Validation

Run the offline tests with:

```bash
uv run pytest tests/preprocess/test_sec_edgar.py tests/preprocess/test_sec_inline_xbrl.py tests/preprocess/test_sec_taxonomy.py tests/configs/test_sec_edgar.py tests/flows/test_sec_edgar.py tests/preprocess/test_sec_filing_archive.py tests/flows/test_sec_filing_archive.py tests/preprocess/test_sec_xbrl_instance.py tests/flows/test_sec_xbrl_instance.py
```

For the bounded live smoke test, set `SEC_USER_AGENT` to a descriptive application name and monitored contact email, then run:

```bash
uv run python scripts/verify_sec_edgar_e2e.py
```

For GitHub Actions, configure `SEC_USER_AGENT` as a repository Actions secret (not a variable); the E2E workflow reads it at runtime and fails explicitly if it is missing. The live smoke test checks structured Company Facts, downloads a primary filing document, extracts Inline XBRL facts/contexts/units, resolves a bounded set of local taxonomy schemas and linkbases, and inventories a bounded accession-folder archive, including native XBRL instance XML from standalone files or XBRL ZIP packages. The network-free deterministic test suite does not require this contact identity.


## Cross-filer beneficial-ownership discovery

Schedule 13D/G filings are often submitted by reporting persons other than the
issuer. Use `search_sec_beneficial_ownership` and the
[`Greenwald ownership search` guide](greenwald_ownership_search.md) to discover
candidate filings across filers. The search uses the issuer name plus supplied
identifiers and deliberately does not filter on filer CIK. Results are
candidates that must be checked against the original filing's cover page and
Item 2; they are not automatically verified issuer relationships.
