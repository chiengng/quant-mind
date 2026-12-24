# SEC Greenwald reported tax-rate review

`build_sec_greenwald_tax_rate_review` pairs explicit `income_tax_expense`
and `pretax_income` metric candidates only when issuer, accession, reported
period start/end and unit match exactly. It retains candidate indices, source
accession, period, unit, reported values and taxonomy mapping status.

The resulting ratio is an observed filing-period diagnostic, not a normalized
tax rate. A tax benefit remains signed and flagged; a non-positive pretax
denominator produces no ratio. Multiple distinct candidate results are
reported as conflicts and none is selected. Consistent multiple candidates
remain visible as multiple observations.

Candidates missing an accession or duration start, or lacking an exact
counterpart, remain unmatched with warnings. Missing evidence is unknown
coverage, not zero. Provisional taxonomy mappings are flagged for concept
review.

This module does not annualize or combine periods, resolve amendments, convert
units, infer statutory or normalized tax rates, remove discrete tax benefits,
or apply tax adjustments to earnings power or EPV. Tax normalization remains
an analyst decision based on filing notes, jurisdiction mix and unusual tax
items.
