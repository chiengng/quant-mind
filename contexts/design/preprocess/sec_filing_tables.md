# Index SEC filing tables and footnotes

## Quick Summary

- **Purpose**: Make filing tables, rows, cells, footnote definitions and local references addressable source evidence.
- **Read when**: Reviewing detailed statement notes, debt schedules, lease commitments, pension tables, equity awards, contingencies and other tabular disclosures.
- **Load next**: Read the [filing tables and footnotes guide](../../../docs/greenwald_filing_tables_footnotes.md) and implementation in `quantmind/preprocess/sec_filing_tables.py`.
- **Status**: Implemented over already-collected archive artifacts and narrative sections; original HTML locators depend on retained raw bytes.

## Contents

- [Input collections](#input-collections)
- [HTML and Markdown table extraction](#html-and-markdown-table-extraction)
- [Footnote and cross-reference evidence](#footnote-and-cross-reference-evidence)
- [Bounds and limitations](#bounds-and-limitations)
- [Referenced HTML footnote definitions](#referenced-html-footnote-definitions)

## Input collections

The index accepts `SecFilingArchiveCollection`, `SecFilingNarrativeIndex`, or both. The inputs must refer to the same issuer. No network requests are made. When both representations contain the same accession and filename, the archive representation takes precedence.

## HTML and Markdown table extraction

If an archive artifact retains original HTML bytes, the parser uses them to retain the table element ID, caption, row/cell order, header cells, local references and parser line positions. When raw bytes are unavailable, extracted Markdown pipe tables are parsed with section and line locators. Table, row, cell and text-size limits are configurable and truncation is surfaced.

## Footnote and cross-reference evidence

Explicit HTML elements marked with footnote/FTN IDs or classes, Inline XBRL `ix:footnote` elements (including chained `ix:continuation` text), and Markdown footnote definitions are indexed separately. HTML table-cell local links and Markdown footnote markers remain attached to their cells. Each footnote/table links to its original typed archive artifact or narrative section.

## Bounds and limitations

This is evidence structuring only. It does not OCR PDFs, reconstruct visual tables, infer missing rows/headers, normalize accounting schemas, resolve cross-filing references, or calculate amounts. Without retained raw HTML bytes, locators refer to extracted text rather than original HTML nodes.


## Referenced HTML footnote definitions

HTML footnote definitions are retained when their element ID is explicitly referenced by an indexed table cell, even when the issuer HTML does not use a conventional footnote or ftn class/ID marker. This lookup is filing-local. HTML fragments inside narrative sections are parsed for the same referenced definitions, with source line offsets retained.
