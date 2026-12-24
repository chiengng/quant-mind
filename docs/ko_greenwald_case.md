# Coca-Cola Greenwald case study (2026-12-24)

This case is deliberately a **reproducible research model**, not a claim that every
Greenwald input is known. Run with:

```bash
python -m quantmind.knowledge.ko_greenwald_case
```

The implementation uses Decimal arithmetic and exposes the input assumptions,
calculation bridges, maintenance-capex deduction, reproduction-cost proxy,
franchise residual, and sensitivities. The corresponding unit test is
`tests/knowledge/test_ko_greenwald_case.py`.

## Important limitations

- Normalized FY EBIT ($15.0B), tax rate (19.7%), 9% capitalization rate,
  maintenance capex = 1.0x annualized depreciation, 15% PP&E uplift, and
  four-year advertising life are analyst assumptions, not reported facts.
- Annualized depreciation is a proxy for maintenance capex. Actual maintenance
  versus growth capex is not separately disclosed; sensitivity varies this
  proxy from 0.8x to 1.2x.
- Advertising capitalization is a crude replacement-cost proxy, not brand
  appraisal. Brand persistence and effectiveness are not directly measured.
- Negative working capital uses broad current balance-sheet categories; accrued
  expenses are not all trade payables.
- Bottler contracts, retailer relationships, territorial rights and distribution
  network replacement costs remain unpriced. Therefore the reproduction bridge
  is partial, not a complete appraisal of the franchise.
- Equity-method investments are added as non-operating assets; equity-method
  earnings must therefore remain excluded from normalized operating earnings.
- The $15.4B tax dispute exposure is an adverse scenario only, not a booked
  base-case liability.
- Quote is the last verified close on 2026-12-23 ($93.59), not a 2026-12-24 close.

All figures are USD billions unless indicated. **A source-level input register
has not yet been integrated into this case module.** The filing facts should not
be treated as fully auditable from this standalone module alone. Do not silently
substitute missing inputs with zero.
