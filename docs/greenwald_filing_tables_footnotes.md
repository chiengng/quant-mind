# SEC filing tables and footnotes

The table/footnote index turns already-collected SEC filing content into
addressable evidence objects. It adds no SEC download path and does not
interpret accounting values.

## Supported inputs

`index_sec_filing_tables` accepts one or both:

- `SecFilingArchiveCollection`, which can retain original accession artifact
  bytes (including primary HTML and exhibits).
- `SecFilingNarrativeIndex`, which contains extracted filing sections.

If both inputs contain the same accession and filename, the archive artifact
is preferred and the narrative representation is skipped to avoid duplicate
tables. Inputs must identify the same issuer CIK.

## Table structure and locators

HTML tables retain the HTML element ID, caption/summary, row and cell order,
header/data markers, cell IDs, local anchor references and parser source-line
numbers when original HTML bytes are available. The original source URL,
SHA-256 and retrieval timestamp are preserved, and the original archive
artifact remains attached.

When only extracted Markdown/text is available, GitHub-flavored pipe tables
are indexed with section IDs and line ranges relative to the extracted filing
text. Explicit Markdown footnote definitions are indexed and cell references
such as `[^note1]` are retained. For HTML, elements with explicit footnote IDs/classes are indexed. In addition,
HTML elements are retained as footnote definitions when their IDs are explicitly
referenced by table cells, even if an issuer uses a nonstandard ID/class. This
also applies to HTML fragments in narrative sections. These lookups are limited
to the same filing accession; definitions are never borrowed across filings.

At the value-candidate stage, resolved definitions are attached to the original
cell candidate. Any cell reference that does not resolve within the same
accession remains visible as an unresolved reference with a warning. The raw
cell reference is never discarded.

The parser is bounded by maximum tables, rows per table, cells per row, cell
text characters, and footnotes. Truncation is recorded in warnings and on the
table object. Review warnings before relying on completeness.

## Limitations

This phase does not OCR scanned PDFs, reconstruct layouts from images, infer
missing table headers, align merged cells into normalized financial schemas,
resolve footnote cross-references across separate filings, or calculate any
amounts. If raw HTML bytes were not retained, source locators refer to the
extracted text rather than original HTML element positions. A missing table
or footnote in this index does not establish that the filing lacked one.

## Example

```python
import asyncio
from datetime import date

from quantmind.configs import SecFilingArchiveCfg
from quantmind.flows import collect_sec_filing_archive
from quantmind.preprocess import index_sec_filing_tables


async def main() -> None:
    """Index raw HTML tables and explicit footnotes from selected SEC filings."""
    archives = await collect_sec_filing_archive(
        "AAPL",
        cfg=SecFilingArchiveCfg(
            user_agent="QuantMind research contact@example.org",
            forms=("10-K", "10-K/A", "10-Q", "10-Q/A"),
            start_date=date(2022, 1, 1),
            max_documents=4,
            max_artifacts=250,
            retain_raw_content=True,
        ),
    )
    index = index_sec_filing_tables(filing_archive=archives)
    for table in index.tables:
        print(
            table.accession_number,
            table.filename,
            table.element_id,
            table.caption,
            table.source_line_start,
            table.row_count,
            table.source_url,
        )
    for note in index.footnotes:
        print(note.accession_number, note.footnote_id, note.text, note.source_url)


if __name__ == "__main__":
    asyncio.run(main())
```

All inputs are bounded by the SEC archive collector and the index limits.
Review collection warnings, index warnings, table truncation flags, unresolved
cell references, and the original filing artifact before citing a table or
footnote.
