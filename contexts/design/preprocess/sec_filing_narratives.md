# Index SEC filing narratives for Greenwald research

## Quick Summary

- **Purpose**: Turn retrieved SEC primary filings and accession artifacts into source-linked narrative sections.
- **Read when**: Searching 10-K, 8-K, proxy or exhibit text for company, franchise, management, risk and capital-allocation evidence.
- **Load next**: Read the [SEC narrative evidence guide](../../../docs/greenwald_narrative_evidence.md) and implementation in `quantmind/preprocess/sec_filing_narratives.py`.
- **Status**: Implemented as a pure transformation over existing SEC filing-document and filing-archive collections.

## Contents

- [Input collections](#input-collections)
- [Section boundaries and locators](#section-boundaries-and-locators)
- [Discovery topics](#discovery-topics)
- [Preservation and limitations](#preservation-and-limitations)

## Input collections

The index accepts either `SecFilingDocuments` (primary filing documents) or `SecFilingArchiveCollection` (primary documents and selected accession artifacts). It does not fetch files itself. All network access, SEC User-Agent enforcement, pacing, archive limits, and SHA-256 calculation remain in the existing collectors.

For archive inputs, readable HTML, PDF, text, Office and spreadsheet artifacts with source records are indexed. Binary-only and failed artifacts are not treated as text; warnings explain what could not be indexed. The full-submission wrapper text file is skipped to avoid duplicating the primary filing.

## Section boundaries and locators

The parser recognizes Markdown heading levels, SEC Item/Part headings and a conservative set of common proxy headings. A heading stack creates a section path. Each section retains its full extracted text, source filename, accession, form, filing/report dates, source URL/hash, heading path and inclusive 1-based line range in the extracted text.

If no headings are recognized, the full document is retained as one `Document text` section. Unclassified sections remain in the index. No content is summarized or removed because a topic classifier did not match it.

## Discovery topics

Multi-label keywords identify likely sections about business and competition, markets, assets and operations, segments/customers, strategy/growth, operating performance, reinvestment, debt/liquidity, risk, legal/regulatory matters, governance, executive compensation, ownership, environment/safety and material current-report events.

Each section retains the exact matched keyword fragments. Topics are retrieval hints only; they are not semantic conclusions, canonical accounting classifications or valuation inputs.

## Preservation and limitations

The parser retains the extracted source text and does not attempt to reconstruct original HTML layout, PDF page coordinates, or table structure. Line locators refer to the extracted text, not the original source layout. HTML extraction may omit complex visual elements; PDF text extraction does not OCR scanned pages. ZIP XBRL bundles remain with the dedicated XBRL flows and are not processed as narrative text a second time.

Source URL and SHA-256 identify the original downloaded file. The filing accession and filename identify where the evidence belongs. Users should always inspect the original filing for tables, exhibits, footnotes and disclosures that extraction may not preserve.

This component obtains and organizes evidence. It does not evaluate competitive advantage, market share, replacement cost, sustainable earnings, maintenance capex, franchise value or management quality.
