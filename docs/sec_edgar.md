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

Each document result retains the filing, original SEC source URL and SHA-256, extracted facts, contexts, units and parser warnings. Facts preserve the taxonomy-qualified concept name, raw lexical value, context and unit references, decimals/precision, scale, sign, transformation format, nil/hidden state, continuation reference and tuple metadata. Contexts preserve entity identifiers, instant/duration periods, explicit dimensions and typed dimension values. Compound units retain numerator and denominator measures.

Decimal conversion is deliberately conservative. Plain decimal strings and the common `numdotdecimal` / `numcommadecimal` Inline XBRL transformations are supported, along with scale and sign. Unsupported transformation formats remain available in `raw_value` and `format`; they are not guessed or coerced. Fractions are retained as numerator/denominator text and converted only when both parts are simple decimal values.

The default `max_documents` is 1 (maximum 10) to keep this deeper extraction bounded. The per-document byte limit defaults to 30 MB. This parser is an extraction layer, not a full XBRL processor: it does not resolve taxonomy schemas/linkbases, validate dimensional relationships, evaluate calculation/presentation networks, apply the entire transformation registry, or infer accounting meaning. Source hashes refer to the original filing bytes, not the extracted representation.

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

Presentation, calculation and definition arcs retain their role, arcrole,
endpoint hrefs/QNames, order, weight, preferred label and dimensional
attributes. The dimensional relationship-set builder follows `all` and
`notAll`, hypercube-dimension, dimension-domain, domain-member and
dimension-default arcs, including `targetRole` transitions. It reports
explicit/typed dimensions, domain members, usability, defaults, open/closed
status, and traversal warnings. These are extracted relationship structures,
not a fact-validation result.

This is still not a conformant XBRL processor or full taxonomy validator. It
does not apply taxonomy package URL remapping, fully interpret role/arcrole
definitions, validate all XML Schema constructs, process all XBRL 2.1 /
Dimensions constraints, evaluate calculation or presentation consistency, or
infer accounting meaning. Large taxonomies can exceed the configured document
or byte limits; in that case the returned data contains unresolved references
and warnings rather than implying that the full DTS was loaded.

For the discovery model, see the [XBRL 2.1 DTS rules](https://www.xbrl.org/Specification/XBRL-2.1/REC-2003-12-31/XBRL-2.1-REC-2003-12-31+corrected-errata-2013-02-20.html) and the [XBRL Dimensions specification](https://specifications.xbrl.org/work-product-index-group-dimensions-dimensions.html). The [SEC standard-taxonomy listing](https://www.sec.gov/files/info/edgar/edgartaxonomies.shtml) and [FASB 2026 taxonomy technical guide](https://xbrl.fasb.org/resources/annualrelease/2026/GAAP_Financial_Reporting_Taxonomy_and_Data_Quality_Committee_Rules_Taxonomy_Technical_Guide.pdf) describe supported standard files and the size/structure of current taxonomy releases.

## Data, provenance, and limitations

- Public endpoints: SEC ticker mapping, submissions JSON, Company Facts JSON and SEC Archives primary filing documents.
- Supply a descriptive User-Agent with a monitored contact email. The client paces requests at a minimum 100 ms interval; SEC fair-access guidance caps aggregate traffic at 10 requests/second.
- Company Facts values are parsed as `Decimal`; original taxonomy/tag, unit, duration/instant dates, accession, form, filed date, fiscal year/period and frame remain attached.
- Filing-document extraction preserves the raw source hash, filing identity and source URL. Extracted Markdown is a text representation, not a byte-for-byte representation of the original filing.
- The HTML-to-Markdown extractor attempts to retain tables, but it is not the source of Inline XBRL facts. Use the separate Inline XBRL flow for tagged facts and contexts.
- Inline XBRL extraction preserves custom concept names and dimensional data. The separate taxonomy flow resolves a bounded DTS using SEC and standard-taxonomy references but does not perform full XBRL validation or accounting interpretation. Company Facts still does not contain every custom taxonomy fact or dimensional segment disclosure.
- No currency/unit conversion, inferred standalone-quarter derivation, or financial statement analysis is performed.

## Validation

Run the offline tests with:

```bash
uv run pytest tests/preprocess/test_sec_edgar.py tests/preprocess/test_sec_inline_xbrl.py tests/preprocess/test_sec_taxonomy.py tests/configs/test_sec_edgar.py tests/flows/test_sec_edgar.py
```

For the bounded live smoke test, set `SEC_USER_AGENT` to a descriptive application name and monitored contact email, then run:

```bash
uv run python scripts/verify_sec_edgar_e2e.py
```

For GitHub Actions, configure `SEC_USER_AGENT` as a repository Actions secret (not a variable); the E2E workflow reads it at runtime and fails explicitly if it is missing. The live smoke test checks structured Company Facts, downloads a primary filing document, extracts Inline XBRL facts/contexts/units, and resolves a bounded set of local taxonomy schemas and linkbases. The network-free deterministic test suite does not require this contact identity.
