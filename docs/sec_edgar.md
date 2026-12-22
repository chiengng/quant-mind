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

## XBRL taxonomy schema and linkbase extraction

Use `collect_sec_taxonomy` to resolve the custom entry-point schema referenced
by a filing and the local linkbases declared by that schema.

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
        max_taxonomy_documents=20,
    )
    result = await collect_sec_taxonomy("AAPL", cfg=cfg)
    for filing in result.documents:
        data = filing.data
        print(
            filing.filing.form,
            len(data.concepts),
            len(data.relationships),
            len(data.labels),
        )
        for relationship in data.relationships:
            print(
                relationship.network,
                relationship.link_role,
                relationship.from_qname,
                relationship.to_qname,
                relationship.order,
            )

asyncio.run(main())
```

The parser extracts XML Schema concept declarations (expanded QName, type,
substitution group, period type, balance, abstract and nillable attributes),
linkbase references, presentation/calculation/definition arcs, dimensional
arc attributes, and language- and role-qualified labels. It preserves link
roles, arcroles, arc order, calculation weight, preferred labels, target
roles, and original locator hrefs. Each retrieved schema/linkbase has a
`SecSource` with its SEC URL, retrieval timestamp and SHA-256 hash.

Taxonomy retrieval is intentionally constrained: the filing's
`link:schemaRef` and schema `link:linkbaseRef` values must resolve to HTTPS
SEC Archives documents in the same accession directory as the primary filing.
Redirects are checked against the same directory; document count, per-file
bytes and aggregate taxonomy bytes are bounded. DTD/entity declarations are
rejected. External taxonomy imports/includes and locators are not followed;
relationships whose endpoints refer to an unavailable external schema retain
their raw href and may have an unresolved QName.

This remains an extraction layer, not a conformant XBRL DTS processor. It does
not resolve taxonomy imports/includes, discover arbitrary DTS dependencies,
process schema substitution semantics, validate dimensional relationship sets,
evaluate presentation/calculation consistency, or perform accounting
interpretation. In particular, relationship graphs are exposed as authored;
no hierarchy or financial meaning is inferred.

## Data, provenance, and limitations

- Public endpoints: SEC ticker mapping, submissions JSON, Company Facts JSON and SEC Archives primary filing documents.
- Supply a descriptive User-Agent with a monitored contact email. The client paces requests at a minimum 100 ms interval; SEC fair-access guidance caps aggregate traffic at 10 requests/second.
- Company Facts values are parsed as `Decimal`; original taxonomy/tag, unit, duration/instant dates, accession, form, filed date, fiscal year/period and frame remain attached.
- Filing-document extraction preserves the raw source hash, filing identity and source URL. Extracted Markdown is a text representation, not a byte-for-byte representation of the original filing.
- The HTML-to-Markdown extractor attempts to retain tables, but it is not the source of Inline XBRL facts. Use the separate Inline XBRL flow for tagged facts and contexts.
- Inline XBRL extraction preserves custom concept names and dimensional data. The separate taxonomy flow resolves local SEC-hosted schemas/linkbases but does not build a complete DTS or interpret accounting meaning. Company Facts still does not contain every custom taxonomy fact or dimensional segment disclosure.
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
