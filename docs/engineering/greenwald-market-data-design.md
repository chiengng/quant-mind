# Greenwald market-data source decision and adapter contract

Status: Yahoo email permission reported by user; adapter implemented, validation and maintainer review pending. Last reviewed: 2026-12-26.

## Approved scope

The user approved Yahoo Finance as the preferred candidate primary automated source for current and historical market-price observations, with Google Finance as a manual/Sheets cross-check, for private research exclusively for their own investment decisions. The user reports that Yahoo itself granted express permission for automated collection by email. The email is not copied into the public repository; retain it privately with the user's records. The implementation is limited to the scope granted by that email. No other provider integration is approved.

This approval is limited to market prices. It does not authorize collection of replacement-cost evidence, customer or supplier data, industry research, competitor economics, analyst estimates, or any other external evidence family.

## Provider assessment

| Source | Intended role | Access and coverage assessment | Decision |
|---|---|---|---|
| Yahoo Finance | Candidate automated primary | Common Python access uses the independent `yfinance` package, which wraps Yahoo's publicly available endpoints; it is not an official Yahoo-supported Finance SDK or service contract. Convenient current and historical OHLC data, but endpoint stability, throttling, adjusted-price behavior and Yahoo's personal-use terms must be reviewed and tested. | Approved by Yahoo via express permission reported by the user; implementation uses the optional yfinance package. Confirm that the permission covers this access method, the requested markets/date ranges, personal research, and local retention before broad operational rollout. |
| Google Finance | Manual cross-check | `GOOGLEFINANCE` in Google Sheets can show current and historical prices, but historical formula results cannot be retrieved through the Sheets API or Apps Script. Quotes may be delayed and market coverage is not universal. | Manual/Sheets cross-check only; not an automated fallback. |
| EOD Historical Data | Alternative for later evaluation | Published API product with broad exchange coverage and historical OHLCV; paid plan and licensing terms would need review. | Not approved; do not integrate. |
| Tiingo | Alternative for later evaluation | Published API and individual-use pricing; coverage, adjustment methodology and license would need evaluation against target markets. | Not approved; do not integrate. |
| Alpha Vantage | Reserve alternative | Documented API with adjusted daily endpoints; full history access is plan-dependent. | Not approved; do not integrate. |

The shortlist is not a provider mandate. Do not add a second vendor simply to create redundancy. If Yahoo's access terms or reliability are not acceptable, stop and request a new explicit provider decision rather than silently switching providers.

## Required access and terms gate

Yahoo's current Terms of Service prohibit accessing or collecting data from Yahoo Services using automated means without Yahoo's express, prior permission (Section 2(d)(9)). The user's approval of Yahoo as the preferred source does not constitute that permission. The `yfinance` project explicitly says it is not affiliated with, endorsed by, or vetted by Yahoo; it uses Yahoo's publicly available APIs and says the API is intended for personal use only. That disclaimer does not override Yahoo's Terms of Service.

The user reports that Yahoo has now granted express prior permission by email. Keep a private copy of that email and confirm its scope covers the access method used here, personal research, requested markets/date ranges, and local retention. Do not broaden collection or redistribute data beyond that scope.

1. Yahoo provides express prior permission that covers this automated personal-research use and local retention; or
2. Yahoo offers a supported licensed data product with applicable written terms that cover the intended use.

If neither is available, keep Yahoo automation disabled. Ask the user to approve a different licensed provider before implementing that provider. Do not treat personal use, low request volume, or use of `yfinance` as a substitute for Yahoo's required permission. Do not redistribute raw market data or expose it in public artifacts.

After permission is established, still confirm practical request limits, throttling behavior, market coverage, delisted-symbol behavior, and historical-correction behavior.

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

1. Obtain and record Yahoo's express prior permission or a supported licensed Yahoo data agreement. Until then, automated Yahoo acquisition is blocked.
2. Only after that gate, implement a bounded, optional Yahoo acquisition function returning a frozen preprocessing dataclass; keep provider imports optional and avoid network calls at import time.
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
