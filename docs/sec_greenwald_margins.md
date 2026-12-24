# SEC Greenwald reported margin review

`build_sec_greenwald_margin_review` pairs gross-profit and operating-income
candidates with revenue only when issuer, accession, reported period start/end
and unit match exactly. It reports gross and operating margin ratios as
filing-period diagnostics and preserves the original candidate indices,
reported amounts and taxonomy mapping statuses.

All candidate pairings remain visible. Different results are flagged as
conflicts without selecting one. Non-positive revenue denominators produce no
ratio. Provisional taxonomy candidates remain flagged for concept review.
Missing accession, period or counterpart evidence remains unmatched and
unknown, not zero.

These are reported margins, not normalized earnings measures. The review does
not annualize, convert units, resolve amendments, remove unusual items, infer
maintenance capex, or apply any valuation adjustment.
