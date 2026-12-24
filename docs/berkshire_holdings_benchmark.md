# Berkshire Hathaway holdings as a Greenwald benchmark universe

## Purpose and boundary

Use Berkshire Hathaway's publicly disclosed listed-equity holdings as a repeatable benchmark universe for testing the Greenwald research and valuation workflow across business models. This is a research selection aid, not a claim that Berkshire's purchase price equals intrinsic value, that Berkshire currently owns every disclosed position, or that its portfolio is a recommendation.

This document does not select a valuation information cutoff, calculate issuer values, or populate financial assumptions. A real issuer valuation still requires an explicitly approved information cutoff and a reviewed issuer-specific evidence packet. The 13F report date is a holdings snapshot, not automatically the valuation cutoff.

## Source snapshot

- Filer: Berkshire Hathaway Inc., CIK 0001067983.
- Form: 13F-HR, accession 0001193125-26-463399.
- Holdings period end: 2026-09-30.
- SEC filing date: 2026-11-16.
- SEC filing: https://www.sec.gov/Archives/edgar/data/1067983/000119312526463399/0001193125-26-463399-index.html
- SEC information table: https://www.sec.gov/Archives/edgar/data/1067983/000119312526463399/60471.html
- Reported 13F value: approximately $304.2 billion across 30 reported security positions. The filing has 89 rows across Berkshire and affiliated reporting managers; repeated rows must be aggregated by security/CUSIP before calculating issuer weights.

The SEC information table is the controlling source for positions, share counts and filed values. Third-party aggregations can help with discovery but must be reconciled to the SEC accession before use.

A Form 13F is not Berkshire's complete portfolio. It is a delayed snapshot of reportable Section 13(f) securities. It does not provide a complete picture of cash, wholly owned subsidiaries, many non-US holdings, most debt securities, short positions or trades after the quarter end. A 13F position does not by itself establish Berkshire's current holding, beneficial ownership in every legal sense, or investment rationale. The filed position value is not a purchase price or an intrinsic-value estimate.

## Candidate issuer set

The Q3 2026 SEC information table's largest disclosed common-equity positions by filed value include the following securities. The weights below are approximate shares of the $304.2 billion reported 13F value.

| Rank | Issuer / security | Ticker / class | Filed value (USD) | Approx. weight | Research treatment |
|---:|---|---|---:|---:|---|
| 1 | Apple Inc. | AAPL | $75.90B | 24.95% | Core operating-company candidate |
| 2 | American Express Company | AXP | $46.10B | 15.16% | Financial institution; separate methodology review |
| 3 | The Coca-Cola Company | KO | $34.43B | 11.32% | Core operating-company candidate |
| 4 | Alphabet Inc. | GOOGL | $27.11B | 8.91% | Core operating-company candidate; combine GOOG and GOOGL for issuer-level analysis, retain share classes for price/share calculations |
| 5 | Bank of America Corporation | BAC | $24.81B | 8.16% | Bank; separate methodology review |
| 6 | Chevron Corporation | CVX | $17.23B | 5.66% | Cyclical energy-company candidate |
| 7 | Occidental Petroleum Corporation | OXY | $14.66B | 4.82% | Energy company; distinguish common equity from Berkshire's preferred/warrant exposure |
| 8 | Moody's Corporation | MCO | $11.20B | 3.68% | Financial information/services operating-company candidate |
| 9 | Chubb Limited | CB | $11.14B | 3.66% | Insurer; separate insurance accounting and float treatment |
| 10 | Alphabet Inc. | GOOG | $9.26B | 3.05% | Same issuer as GOOGL; do not double-count at issuer level |

The source's 30 security positions include multiple share classes for Alphabet, Lennar and Liberty Live. The benchmark must distinguish security-level records from issuer-level research cases. Do not count GOOG and GOOGL as two separate companies or double-count their business fundamentals.

## Suggested staged benchmark

### Stage 1 — core operating businesses

Start with Apple, Coca-Cola and Alphabet as contrasting operating-company cases. They exercise technology/platform economics, branded consumer goods, and a diversified advertising/cloud/platform model. Each needs its own accounting policy review; a shared framework does not imply shared assumptions.

Coca-Cola is a natural first candidate given the earlier research discussion, but it is not selected by this document. Confirm the issuer and valuation information cutoff before creating an issuer-specific valuation run.

### Stage 2 — cyclical and asset-intensive businesses

Add Chevron and Occidental to test commodity-cycle normalization, depletion, maintenance capital expenditure, environmental obligations, and the separation of preferred securities/warrants from common equity. Do not use a single-cycle earnings observation as sustainable earnings.

### Stage 3 — financial institutions and insurers

American Express, Bank of America and Chubb should not be treated as ordinary industrial companies without a methodology review. For banks and insurers, debt, deposits, insurance liabilities, regulatory capital, investment assets and float are part of operating economics. Conventional enterprise-value, net-debt and maintenance-capex assumptions may be inappropriate. First add sector-specific accounting and valuation contracts or explicitly exclude these cases from a standard industrial Greenwald run. Moody's can be studied as a financial-information/services operating company, not as a bank.

## Required comparison protocol

For each approved issuer:

1. Pin the legal issuer, CIK, security class, exchange and reporting currency.
2. Pin one valuation information cutoff. Collect only information publicly available by that cutoff for a point-in-time valuation.
3. Preserve the 13F snapshot separately as portfolio context; do not use its holdings date as an implicit valuation date.
4. Collect and adjudicate SEC filings, XBRL facts, notes, amendments, narrative disclosures and source coverage. Preserve conflicting observations and missing evidence.
5. Research material non-SEC inputs, including asset condition, replacement cost, maintenance versus growth capex, industry economics and franchise durability.
6. Calculate NAV and no-growth EPV independently, with named assumptions and sensitivities. Do not silently add the two values.
7. Obtain an independently sourced market-price observation for the same security class and a clearly stated timestamp/date. Match currency and share basis; adjust for splits where necessary.
8. Compare intrinsic value per share with market price per share, show the implied discount/premium and margin-of-safety entry price, and report sensitivity ranges. Do not infer investment merit from Berkshire's holding or from a single point estimate.
9. Keep a second, explicitly labelled current-market-price comparison separate from the historical point-in-time comparison if the two dates differ.

A valuation based on information available at date T must not use a price or filing published after T as if it were known at T. A current price can be shown as a later observation, but label it as such and do not mix it into the historical information set.

## Deliverables for each case

- Immutable SEC source snapshot with accession IDs, URLs, hashes, collection bounds, retrieval timestamps, warnings and coverage report.
- Adjudicated financial fact set with period, unit, currency, dimensions, filing date and evidence ID for every selected observation.
- Explicit normalization ledger and asset-value bridge, with per-line evidence and assumption mappings.
- EPV bridge with normalized metric, per-adjustment provenance, tax, maintenance capex, capitalization rate, net debt and diluted shares.
- Franchise analysis and scenario sensitivities, with external research evidence and unresolved requirements visible.
- Dated market-price record and share-class/corporate-action reconciliation.
- Reproducible validation report, test results and a concise list of unknowns.

## Parallel work and sequencing

The 13F parsing and issuer/security crosswalk can be prepared independently from issuer valuation. Once an issuer and information cutoff are approved, SEC acquisition should respect the collector's sequential request pacing. After the source snapshot exists, independent research streams can work on (a) accounting fact adjudication, (b) asset and liability analysis, and (c) industry/franchise research. They must converge on the same cutoff, reporting periods and currency before valuation inputs are assembled.
