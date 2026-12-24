# Coca-Cola Greenwald case study (2026-12-24)

This case exercises the repository's existing Greenwald contracts. It is not a
parallel valuation implementation and it is not a complete investment appraisal.

Run it with:

```bash
python -m quantmind.knowledge.ko_greenwald_case
```

The builder returns:
- a `GreenwaldAccountingNormalization` with an explicit LTM roll-forward;
- a `GreenwaldEarningsPowerBridge` using the shared EPV calculation contract;
- a partial `GreenwaldAssetValueBridge` with asset-level evidence and
  assumption lineage; and
- a filing-level source register keyed by evidence ID.

## Filing evidence

| Input | Filing / source |
|---|---|
| FY2025 operating income ($13.762B) | [FY2025 Form 10-K, accession 0001628280-26-010047](https://www.sec.gov/Archives/edgar/data/21344/000162828026010047/ko-20251231.htm) |
| Nine-month 2026 operating income ($13.496B) | [Q3 2026 Form 10-Q, accession 0001628280-26-067844](https://www.sec.gov/Archives/edgar/data/21344/000162828026067844/ko-20261002.htm) |
| Nine-month 2025 comparative operating income ($11.921B) | [Q3 2026 Form 10-Q](https://www.sec.gov/Archives/edgar/data/21344/000162828026067844/ko-20261002.htm) |
| Balance-sheet and advertising inputs | [Q3 2026 Form 10-Q](https://www.sec.gov/Archives/edgar/data/21344/000162828026067844/ko-20261002.htm) |

The case constructs LTM operating income as:

```text
FY2025 operating income
+ 9M2026 operating income
- 9M2025 operating income
= 13.762 + 13.496 - 11.921
= USD 15.337B
```

This is a derived LTM value, not a reported FY2026 result. The normalized metric
retains the three source evidence IDs, identifies FY2025 as the reported base
period, and retains the signed roll-forward adjustment.

## Explicit analyst assumptions

- Normalized tax rate: 19.7%.
- Maintenance capex: annualized nine-month D&A of $1.044B, used as a proxy;
  after-tax maintenance capex is $0.838332B.
- Capitalization rate: 9%.
- Net debt: $4.314B, after adding cash/short-term investments, marketable
  securities and equity-method investments to the balance-sheet bridge.
- Diluted shares: 4.313B, based on the nine-month diluted weighted-average
  share count.
- PP&E replacement uplift: 15%, or $2.7756B.
- Advertising investment proxy: $12.584B, based on annualized nine-month
  advertising expense and a four-year half-life convention.

These are explicit analyst assumptions or derived values, not all reported facts.
Equity-method earnings must be excluded from normalized operating earnings if
the equity-method investment carrying value is included in the non-operating
asset bridge.

## Asset-valuation limitation

The reproduction bridge is deliberately partial. It includes selected
financial/current assets, a PP&E replacement uplift and an advertising-spend
proxy, while deducting total liabilities. It omits unappraised trademarks,
goodwill and other asset categories. The resulting NAV is therefore not a
complete reproduction appraisal and is not suitable for calculating a
definitive Greenwald franchise residual. The code intentionally does not build
a franchise-value analysis from this incomplete asset basket.

The $15.4B potential IRS dispute exposure is not deducted as a base-case
liability. It requires a separate adverse scenario with its own evidence and
assumption bindings.

## What this case demonstrates—and does not

It demonstrates that the existing normalization, EPV and asset-value contracts
can be composed into a reproducible issuer-specific calculation while retaining
source and assumption lineage.

It does not automate the economic judgement needed to estimate sustainable
earnings, maintenance capex, brand replacement cost, bottler-network value,
legal exposure or moat durability. Missing evidence is not silently converted
to zero, and this partial asset bridge must not be presented as a completed
Greenwald valuation.
