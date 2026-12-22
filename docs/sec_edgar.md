# SEC EDGAR ingestion (Phase 1)

QuantMind can collect public SEC filing metadata and standard XBRL Company Facts without an API key or paid data provider.

```python
import asyncio
from datetime import date
from quantmind.preprocess.sec_edgar import SecEdgarClient

async def main():
    async with SecEdgarClient(user_agent="QuantMind research contact@example.org") as sec:
        result = await sec.collect("AAPL", start_date=date(2020, 1, 1))
        print(result.issuer, len(result.filings), len(result.facts))
        for metric, fact in result.normalized:
            print(metric, fact.value, fact.unit, fact.end, fact.accession_number)

asyncio.run(main())
```

## Data and limitations

- Public endpoints: SEC ticker mapping, submissions JSON, and XBRL Company Facts JSON.
- Supply a descriptive User-Agent with a monitored contact email. The client paces requests at a minimum 100 ms interval; SEC fair-access guidance caps aggregate traffic at 10 requests/second.
- Values are parsed as `Decimal`; original taxonomy/tag, unit, duration/instant dates, accession, form, filed date, fiscal year/period and frame remain attached.
- Amendments are retained as separate accessions. No implicit quarterly derivation, currency conversion, or unit conversion is performed.
- Normalization is intentionally limited to a small explicit US-GAAP concept map. Company Facts does not contain all custom taxonomy facts or dimensional segment disclosures; full Inline XBRL and custom-tag parsing are outside Phase 1.

## Validation

Run the offline tests with:

```bash
uv run pytest tests/preprocess/test_sec_edgar.py tests/configs/test_sec_edgar.py tests/flows/test_sec_edgar.py
```

For a bounded live smoke test, set `SEC_USER_AGENT` to a descriptive application name and monitored contact email, then run `uv run python scripts/verify_sec_edgar_e2e.py`. For GitHub Actions, configure `SEC_USER_AGENT` as a repository Actions secret (not a variable); the E2E workflow reads it at runtime. The smoke-test script fails when this value is missing rather than reporting a successful skip. The live request is separate from the network-free default verification suite.
