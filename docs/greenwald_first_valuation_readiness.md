# First Greenwald valuation: implementation and evidence readiness

This is a code-and-test audit of the first issuer-level Greenwald valuation path.
It is a delivery checklist, not a valuation, investment recommendation, or claim
that SEC evidence is complete. Recheck this matrix when the implementation changes.

## Executive status

The calculation primitives are implemented. The first valuation is now primarily
an issuer-specific research and evidence-adjudication exercise, not a missing
valuation-formula exercise. The repository can ingest and index SEC records,
diagnose coverage, compare selected observations, preserve explicit accounting
normalizations and assumptions, and calculate asset value and EPV. It does not
automatically decide which filing fact is authoritative, estimate asset marks,
derive maintenance capex, or prove franchise durability.

No issuer or valuation cutoff is selected by this document. A first worked case
must use an explicitly approved issuer and information cutoff. No illustrative
example values should be mistaken for real issuer inputs.

## Requirement-to-source-to-output matrix

| Requirement | Current implementation | Tests / evidence | Status and remaining work |
|---|---|---|---|
| Resolve issuer identity and SEC filing history | SEC EDGAR collector, submissions and Company Facts; issuer-scoped dossier | `quantmind/flows/sec_edgar.py`; `quantmind/preprocess/sec_greenwald_dossier.py`; `tests/flows/test_sec_edgar.py`; `tests/preprocess/test_sec_greenwald_dossier.py` | **Implemented, bounded.** Confirm CIK, filing forms, filing dates and configured collection bounds for the chosen issuer. |
| Preserve as-filed statement and note evidence | Financial Statement and Notes archives retain source values, tags, dimensions, periods and archive hashes | `quantmind/preprocess/sec_financial_statement_notes.py`; `tests/flows/test_sec_financial_statement_notes.py`; `tests/preprocess/test_sec_financial_statement_notes.py` | **Implemented, bounded.** Review warnings, custom tags, dimensions and archive periods against original filings. |
| Capture filing narrative, tables, footnotes and risk disclosures | Filing archive and source-linked narrative/table/footnote indexes | `quantmind/preprocess/sec_filing_narratives.py`; `quantmind/preprocess/sec_filing_tables.py`; `tests/preprocess/test_sec_filing_narratives.py`; `tests/preprocess/test_sec_filing_tables.py` | **Implemented, bounded.** Inspect source documents where extraction limits or ambiguous classifications matter. |
| Combine evidence into one issuer research index | Unified Greenwald dossier with topic coverage, filing history, evidence IDs and preserved typed source records | `quantmind/preprocess/sec_greenwald_dossier.py`; `tests/preprocess/test_sec_greenwald_dossier.py` | **Implemented.** Topic labels are discovery hints, not accounting conclusions. |
| Report collection scope and readiness | Source coverage report, source scopes, warnings, readiness states and snapshot hash | `quantmind/preprocess/sec_evidence_coverage.py`; `quantmind/preprocess/sec_greenwald_readiness.py`; `tests/preprocess/test_sec_evidence_coverage.py`; `tests/preprocess/test_sec_greenwald_readiness.py` | **Implemented.** A ready state is not proof of complete EDGAR coverage. Missing/empty evidence remains unknown, never zero. |
| Compare competing SEC observations | Exact concept/unit/period/dimension comparison candidates; consistent, conflict, period-change and non-comparable states | `quantmind/knowledge/greenwald_evidence_comparison.py`; `tests/knowledge/test_greenwald_evidence_comparison.py` | **Partially implemented.** Comparisons are surfaced; an analyst must adjudicate authoritative filings, amendments, custom tags and economic meaning. No silent winner. |
| Normalize accounting and sustainable earnings | Typed normalization model with reported metrics, signed adjustments, evidence IDs, assumptions and unresolved comparison IDs | `quantmind/knowledge/greenwald.py`; `tests/knowledge/test_greenwald.py`; `quantmind/knowledge/greenwald_valuation.py` | **Partially implemented.** The model and bridge preserve analyst-selected inputs; no automatic GAAP-to-economic-earnings policy or source selection. A case analyst must justify each adjustment. |
| Estimate asset value | Asset valuation model and evidence-linked asset bridge for liquidation/reproduction NAV | `quantmind/knowledge/greenwald.py`; `quantmind/knowledge/greenwald_asset_valuation.py`; `tests/knowledge/test_greenwald_asset_valuation.py` | **Calculation implemented; appraisal manual.** Cash, working capital, PP&E, intangibles, investments and other asset marks need issuer-specific evidence and explicit haircuts/replacement assumptions. |
| Calculate earnings power value | EPV bridge selects one normalized metric and requires bound, cutoff-matched tax, maintenance capex, capitalization rate, net debt and diluted-share assumptions | `quantmind/knowledge/greenwald_valuation.py`; `tests/knowledge/test_greenwald_valuation.py` | **Calculation implemented; key economics manual.** Sustainable earnings and maintenance capex are not inferred from SEC totals. |
| Assess franchise value and scenario sensitivity | Franchise analysis, scenario calculations and margin-of-safety artifacts | `quantmind/knowledge/greenwald_franchise_value.py`; `quantmind/knowledge/greenwald_scenarios.py`; `quantmind/knowledge/greenwald_margin_of_safety.py`; corresponding `tests/knowledge/test_greenwald_*` | **Calculation/sensitivity implemented; franchise judgment manual.** A positive residual is not proof of a durable moat. An explicit-assumption growth/fade calculation is now available from an EPV bridge; annual growth, terminal growth and discount assumptions still require analyst support. Competitive advantage remains an evidence-led human assessment. |
| Roll up criterion evidence and unresolved issues | Criterion validation report aligns company, cutoff, period, units, shares, claims and linked comparison IDs | `quantmind/knowledge/greenwald_validation.py`; `tests/knowledge/test_greenwald_validation.py` | **Implemented as a conservative research control.** It does not establish that criteria are satisfied or produce an aggregate score. |
| Compare intrinsic value with market price | Margin-of-safety model requires market-price evidence and an explicit required-discount assumption; subsequent quotes have a separate observation date | `quantmind/knowledge/greenwald_margin_of_safety.py`; `tests/knowledge/test_greenwald_margin_of_safety.py` | **Calculation implemented; market data and decision are separate.** Same-cutoff comparison is the default. A later quote requires explicit opt-in, is recorded with its own date and cannot predate the valuation cutoff. Currency must match. |

## Minimum evidence packet for the first worked valuation

1. **Decision scope** — approved issuer identity (legal name and CIK), valuation
   information cutoff, reporting period, currency and share-count scale.
2. **SEC source snapshot** — configured forms/date bounds, source URLs and hashes,
   filing/accession history, coverage report, readiness report and all warnings.
3. **Adjudicated statements** — selected balance-sheet and income/cash-flow
   observations with evidence IDs; alternatives, amendments, custom tags and
   unresolved conflicts retained and explained.
4. **Asset bridge inputs** — explicit marks for material asset categories,
   liabilities, preferred claims and diluted shares. Each changed asset mark
   requires a rationale, named assumption and evidence.
5. **Normalized earnings** — selected operating-earnings metric, period-aligned
   adjustments, signed rationales, supporting evidence and unresolved comparison
   IDs. Do not treat every unusual item as non-recurring by default.
6. **EPV assumptions** — normalized tax rate, after-tax maintenance capex,
   capitalization rate, net debt and diluted shares. Each is a named,
   cutoff-matched assumption with a source and rationale.
7. **External research** — maintenance-versus-growth capex, asset condition or
   replacement cost, customer/product/industry economics, market share,
   pricing power, retention and competitive durability as relevant. SEC
   disclosures alone cannot establish these.
8. **Independent outputs** — liquidation/reproduction NAV and no-growth EPV
   calculated separately, plus explicit sensitivities. Do not add NAV and EPV
   unless a separately justified combination method is specified.
9. **Quality review** — criterion validation report, unresolved conflicts,
   source limitations, negative/zero edge cases, reproducibility and a
   clear list of what remains unknown.
10. **Optional market comparison** — point-in-time market price and required
    margin-of-safety assumption, with matching currency and cutoff.

## Parallel work and sequencing constraints

Offline code review, documentation, unit tests and model-level validation can
run independently. SEC acquisition in
`collect_sec_greenwald_research` is intentionally sequential because the SEC
clients share a request-pacing clock. Do not parallelize SEC requests to reduce
wall-clock time. Once the source snapshot exists, independent analyst work on
asset marks, accounting normalization and external industry research can
proceed in parallel, then converge on one shared cutoff and reporting period.


## Execution artifacts

- [First issuer valuation runbook](greenwald_first_valuation_runbook.md) defines
  the sequential SEC acquisition, parallel analyst workstreams, convergence
  controls and exit gate.
- [Issuer input ledger template](greenwald_input_ledger_template.md) provides
  blank registers for source facts, adjudication, asset marks, normalized
  earnings, EPV assumptions, franchise research and market-price observations.

The margin-of-safety implementation now supports an explicitly enabled
subsequent market-price observation. The valuation `as_of` remains the
information cutoff; `market_price_as_of` records the quote date separately.
A later price is a comparison observation only and must not feed back into the
historical valuation's evidence set or assumptions.

## First-valuation exit criteria

A first worked valuation is ready for review only when:

- The issuer and information cutoff are explicit and unchanged across artifacts.
- The SEC source snapshot, source scopes, warnings and coverage limitations are
  attached and reviewed.
- No unresolved source conflict is silently treated as settled.
- Asset and EPV inputs use matching periods, currencies, share scales and
  diluted-share counts.
- Every numerical adjustment and assumption has a rationale, source and
  as-of date; reported facts remain distinguishable from estimates.
- External requirements are marked outstanding unless supported by evidence.
- NAV and EPV are presented as independent lenses with sensitivity to material
  assumptions.
- The validation report and a reproducible test run accompany the research
  artifact.

Until these conditions are met, the correct output is a readiness gap report,
not an intrinsic-value point estimate.
