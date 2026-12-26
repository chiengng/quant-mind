# Greenwald market-data source decision and adapter contract

Status: approved candidate source; implementation is gated on final access/terms review and the repository's required maintainer review. Last reviewed: 2026-12-26.

## Approved scope

The user approved Yahoo Finance as the candidate primary automated source for current and historical market-price observations, with Google Finance as a manual/Sheets cross-check, for private research exclusively for their own investment decisions. No other provider integration is approved.

This approval is limited to market prices. It does not authorize collection of replacement-cost evidence, customer or supplier data, industry research, competitor economics, analyst estimates, or any other external evidence family.

## Provider assessment

| Source | Intended role | Access and coverage assessment | Decision |
|---|---|---|---|
| Yahoo Finance | Candidate automated primary | Common Python access uses the independent `yfinance` package, which wraps Yahoo's publicly available endpoints; it is not an official Yahoo-supported Finance SDK or service contract. Convenient current and historical OHLC data, but endpoint stability, throttling, adjusted-price behavior and Yahoo's personal-use terms must be reviewed and tested. | Approved candidate, conditional on access/terms review; not yet implemented. |
| Google Finance | Manual cross-check | `GOOGLEFINANCE` in Google Sheets can show current and historical prices, but historical formula results cannot be retrieved through the Sheets API or Apps Script. Quotes may be delayed and market coverage is not universal. | Manual/Sheets cross-check only; not an automated fallback. |
| EOD Historical Data | Alternative for later evaluation | Published API product with broad exchange coverage and historical OHLCV; paid plan and licensing terms would need review. | Not approved; do not integrate. |
| Tiingo | Alternative for later evaluation | Published API and individual-use pricing; coverage, adjustment methodology and license would need evaluation against target markets. | Not approved; do not integrate. |
| Alpha Vantage | Reserve alternative | Documented API with adjusted daily endpoints; full history access is plan-dependent. | Not approved; do not integrate. |

The shortlist is not a provider mandate. Do not add a second vendor simply to create redundancy. If Yahoo's access terms or reliability are not acceptable, stop and request a new explicit provider decision rather than silently switching providers.

## Required access and terms gate

Before enabling an automated Yahoo adapter in routine research:

1. Review the current Yahoo Finance terms applicable to the actual access method and confirm that private, non-commercial research and local retention of retrieved observations are permitted.
2. Record that `yfinance` is a third-party, independently maintained wrapper and that Yahoo does not provide a supported public Finance API contract through that package.
3. Confirm practical request limits, throttling behavior, market coverage, delisted-symbol behavior, and the behavior of historical corrections.
4. Do not redistribute raw market data or expose it in public artifacts.
5. If terms are ambiguous or disallow the intended access/storage, keep the integration disabled and return to the user for a different source decision.

No API key or credential is required by the common `yfinance` route; do not solicit or store credentials unless the selected access method later requires them.

## Observation contract

Reuse and extend the existing `GreenwaldMarketPriceObservation` and `GreenwaldCaseMarketObservation` models. Do not create a second canonical price-observation hierarchy.

Every fetched observation must preserve:

- Issuer/security identity: issuer name or CIK where known, provider symbol, exchange/venue, and security/share class where applicable.
- Price value and currency (ISO 4217); never infer currency from the issuer's reporting currency.
- Price basis: raw close, adjusted close, or intraday observation. Never silently substitute one basis for another.
- Observation timestamp/date and timezone convention; distinguish daily session date from retrieval time.
- Retrieval timestamp in UTC.
- Provider name and source URI/reference, plus a stable evidence ID and content hash for the retained source payload/normalized record.
- Corporate-action treatment and adjustment policy, including whether dividends and splits are reflected.
- Requested interval, date range and any provider warnings or missing sessions.

The provider adapter must not decide which price basis is economically appropriate for a valuation. The caller must choose it explicitly.

## Temporal and valuation safeguards

- Keep the valuation information cutoff, market observation time, and retrieval time as separate fields.
- Never use a price observed after a historical valuation cutoff as evidence inside that historical valuation. A later quote may be recorded only as an explicitly subsequent comparison.
- A quote date is not necessarily the exchange close timestamp. Record the provider's date semantics and timezone rather than inventing an exact close time.
- Reject ambiguous symbol/exchange mappings and missing currency rather than guessing.
- Do not forward-fill missing trading sessions or silently replace a missing quote with zero.
- Preserve raw and adjusted prices separately when both are available.

## Implementation plan

1. Finalize the access/terms review and record the result.
2. Implement a bounded, optional Yahoo acquisition function returning a frozen preprocessing dataclass; keep provider imports optional and avoid network calls at import time.
3. Map that acquisition result into the existing Greenwald observation models at the application boundary; retain backwards compatibility for old serialized observations.
4. Add offline mocked tests for success, empty results, missing metadata, provider exceptions, timezone and adjustment semantics.
5. Add a focused example and a bounded live smoke script. Keep the smoke out of deterministic `scripts/verify.sh`; wire it into the existing E2E workflow and catalog only after implementation.
6. Refactor the existing market-price path to remove duplicated conversion/validation while preserving existing public fields and archived case compatibility.
7. Compare a representative sample against Google Sheets manually before treating the adapter as accepted for routine use.

## Refactor boundaries

- Keep `quantmind/knowledge` provider-neutral and free of network dependencies.
- Keep acquisition and parsing in `quantmind/preprocess`; that layer may depend only on `quantmind.utils`.
- Do not add a provider registry, generic backend hierarchy, or an abstraction shared by one provider only.
- Introduce a shared source protocol only when a second real automated provider is approved and implemented.
- Keep all SEC acquisition sequential; market-price retrieval must not alter SEC request pacing or collection order.

## Current repository foundation

The repository already has:

- `GreenwaldMarketPriceObservation` for price, currency, observation timestamp, source and evidence ID.
- `GreenwaldCaseMarketObservation` for dated market observations in a research-case manifest.
- Margin-of-safety validation that separates a later market-price observation from the valuation information cutoff.
- A deterministic report that renders supplied market observations with source URI and hash.

The new adapter should populate and strengthen this foundation, not duplicate it.
