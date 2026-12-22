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

## Data, provenance, and limitations

- Public endpoints: SEC ticker mapping, submissions JSON, Company Facts JSON and SEC Archives primary filing documents.
- Supply a descriptive User-Agent with a monitored contact email. The client paces requests at a minimum 100 ms interval; SEC fair-access guidance caps aggregate traffic at 10 requests/second.
- Company Facts values are parsed as `Decimal`; original taxonomy/tag, unit, duration/instant dates, accession, form, filed date, fiscal year/period and frame remain attached.
- Filing-document extraction preserves the raw source hash, filing identity and source URL. Extracted Markdown is a text representation, not a byte-for-byte representation of the original filing.
- The HTML extractor attempts to retain tables, but the result is not a full-fidelity Inline XBRL model. No semantic interpretation, custom taxonomy mapping, dimensional segment model, currency conversion, unit conversion, or inferred standalone-quarter derivation is performed.
- Company Facts does not contain every custom taxonomy fact or dimensional segment disclosure. Full Inline XBRL fact/context parsing and custom-tag extraction remain future work.

## Validation

Run the offline tests with:

```bash
uv run pytest tests/preprocess/test_sec_edgar.py tests/configs/test_sec_edgar.py tests/flows/test_sec_edgar.py
```

For the bounded live smoke test, set `SEC_USER_AGENT` to a descriptive application name and monitored contact email, then run:

```bash
uv run python scripts/verify_sec_edgar_e2e.py
```

For GitHub Actions, configure `SEC_USER_AGENT` as a repository Actions secret (not a variable); the E2E workflow reads it at runtime and fails explicitly if it is missing. The live smoke test checks structured facts and downloads one primary filing document. The network-free deterministic test suite does not require this contact identity.
