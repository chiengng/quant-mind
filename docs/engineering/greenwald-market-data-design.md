# Greenwald market-data source decision and adapter contract

Status: Yahoo daily-history code, case-archive integration, mapping refactor and legacy archive-hash compatibility merged; operational acceptance pending. Last reviewed: 2026-12-26.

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

Yahoo's current Terms of Service prohibit automated collection without express prior permission (Section 2(d)(9)). The user reports that Yahoo itself granted express permission by email. Retain the email privately; do not commit the correspondence or personal contact details to this public repository. Before routine rollout, verify that the email covers the yfinance access method used here, the intended personal-research purpose, target markets/date ranges, request limits, and local retention. Do not broaden collection or redistribute data beyond that permission's scope.

The implementation uses the optional `yfinance` package, which is not affiliated with or endorsed by Yahoo and is not an official Yahoo SDK. The permission email, not the package's personal-use disclaimer, is the asserted authorization basis. No API key is required by this route. Keep requests bounded and sequential unless the permission expressly allows otherwise; respect any Yahoo-imposed rate, market, retention, or use restrictions.

Google Finance remains a manual/Sheets cross-check only. EODHD, Tiingo and Alpha Vantage remain unapproved; do not silently switch providers. Do not redistribute raw market data or expose it in public artifacts.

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

1. The user reports Yahoo's express prior permission by email. Retain the email privately and verify that it covers the yfinance access method, personal-research purpose, target markets/date ranges, request limits and local retention before any live smoke or routine collection.
2. PR #297 merged bounded optional Yahoo daily-history acquisition in a frozen preprocessing dataclass; imports are lazy and module import makes no network calls. Intraday quote snapshots remain unimplemented and require a separate interval/latency decision.
3. PR #298 merged the acquisition mapping into existing Greenwald observation models, preserving both provider Close and Adj Close, explicit price basis, timezone and corporate actions with additive backwards-compatible fields; the deterministic report renders the complete provenance.
4. PR #299 merged a verified case-bundle append flow and CLI. The caller must explicitly confirm issuer name, provider symbol, date range and price basis; the flow checks currency, makes identical appends idempotent, rejects changed provider responses for an existing observation key, and preserves typed artifacts.
5. Offline mocked tests cover provider success/failure, empty history, metadata/action/timezone errors, price-basis validation, archive replay and report provenance. Keep live provider smoke outside deterministic `scripts/verify.sh`; run only after the email scope has been checked.
6. PR #300 completed the shared mapping refactor and added canonical-hash compatibility for legacy market observations. Remaining operational acceptance: verify Yahoo email scope, run a bounded live smoke, and manually compare representative observations with Google Sheets.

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
- A deterministic report that renders both close series, selected price basis, provider symbol, exchange/timezone, corporate actions, retrieval timestamp, source URI and hash (merged in PR #298).

The current Yahoo adapter returns daily history bars, not a separately timestamped intraday quote. Do not describe the latest daily bar as a real-time quote. The append CLI and archive/report replay are implemented on dependent draft PR #299; exact-head CI and merge remain pending.

The new adapter should populate and strengthen this foundation, not duplicate it.
