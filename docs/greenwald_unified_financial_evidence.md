# Unified SEC financial evidence index

The unified index connects four existing SEC evidence families without adding
another collector or changing their source contracts:

- Company Facts observations from `collect_sec_financials`.
- SEC Financial Statement and Notes records from
  `index_sec_financial_statement_notes`.
- Inline XBRL facts, contexts and units from `collect_sec_inline_xbrl`.
- Native XBRL instance facts, contexts and units from
  `collect_sec_xbrl_instances`.

Call `index_sec_financial_evidence` with any one or more already-collected
results. All supplied sources must identify the same issuer CIK. Collection
warnings are propagated to the result.

## Source preservation

Each unified observation keeps a typed `source_record` containing the
original parsed record. The index also supplies common navigation fields for
issuer, accession, form, dates, concept, value, units, context and filing
artifact. Inline and native XBRL records link back to the original typed
context and unit objects when their references resolve. The source URL,
SHA-256 and retrieval timestamp are preserved where the input result provides
them.

Financial Statement and Notes values remain their original lexical strings.
Inline and native XBRL values remain the source parser's raw lexical text;
parsed numeric values, scales, decimals, transformations and XML attributes
remain available on the attached source record. Company Facts values have
already been parsed by the existing collector as `Decimal`, so their unified
`raw_value` is the decimal string representation held by that record, not a
claim to preserve JSON number formatting.

No observation is selected as a winner. Repeated facts, dimensional variants,
amendments, different taxonomies and differences across source families remain
separate. The index does not convert units, infer quarters, collapse contexts,
or resolve discrepancies.

## Example

```python
import asyncio
from datetime import date

from quantmind.configs import (
    SecFinancialsCfg,
    SecFinancialStatementNotesCfg,
    SecInlineXbrlCfg,
    SecXbrlInstanceCfg,
)
from quantmind.flows import (
    collect_sec_financial_statement_notes,
    collect_sec_financials,
    collect_sec_inline_xbrl,
    collect_sec_xbrl_instances,
)
from quantmind.preprocess import (
    index_sec_financial_evidence,
    index_sec_financial_statement_notes,
)

USER_AGENT = "QuantMind research contact@example.org"

async def main():
    company_facts = await collect_sec_financials(
        "AAPL", cfg=SecFinancialsCfg(user_agent=USER_AGENT)
    )
    notes_collection = await collect_sec_financial_statement_notes(
        "AAPL",
        cfg=SecFinancialStatementNotesCfg(
            user_agent=USER_AGENT,
            dataset_urls=(
                "https://www.sec.gov/files/dera/data/"
                "financial-statement-notes-data-sets/2026_11_notes.zip",
            ),
            start_date=date(2020, 1, 1),
        ),
    )
    notes = index_sec_financial_statement_notes(notes_collection)
    inline = await collect_sec_inline_xbrl(
        "AAPL", cfg=SecInlineXbrlCfg(user_agent=USER_AGENT, max_documents=3)
    )
    native = await collect_sec_xbrl_instances(
        "AAPL", cfg=SecXbrlInstanceCfg(user_agent=USER_AGENT, max_documents=3)
    )
    dossier = index_sec_financial_evidence(
        company_facts=company_facts,
        financial_statement_notes=notes,
        inline_xbrl=inline,
        native_xbrl=native,
    )
    print("records by source:", dossier.source_counts)
    for item in dossier.evidence[:10]:
        print(item.source_kind, item.concept, item.raw_value, item.source.url if item.source else None)

asyncio.run(main())
```

The example is intentionally bounded; tune form, date and document limits for
a research question and inspect all warnings. Existing collectors have
different coverage and selection bounds, so an absent source observation is
not evidence that the issuer did not disclose the item.

## Greenwald research use

The unified index is an evidence navigation layer for researching asset
records, obligations, operating earnings, reinvestment, growth, segments and
risk disclosures. It does not calculate liquidation or reproduction asset
value, normalized earnings power, maintenance capex, franchise returns,
intrinsic value or margin of safety. Those require source interpretation,
industry research and explicit analyst judgments.
