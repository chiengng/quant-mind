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

Run the offline parser tests with `uv run pytest tests/preprocess/test_sec_edgar.py`. Live SEC requests are intentionally excluded from default verification; run the example manually with your own contact User-Agent.
