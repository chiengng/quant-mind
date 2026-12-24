# Greenwald criterion validation

`build_greenwald_validation_report` joins SEC dossier readiness with the
existing evidence-linked accounting and valuation artifacts. It is a research
control, not an investment recommendation or an automated Greenwald score.

## Status semantics

- `partially_supported`: issuer-linked evidence is indexed and available, but
  it does not establish that the criterion is satisfied.
- `insufficient_evidence`: evidence is missing or the readiness report records
  a material limitation.
- `conflicted`: an attached unresolved comparison is classified as a same-
  period conflict or a non-comparable observation.
- `not_assessed`: neither criterion evidence nor a valuation artifact was
  supplied. This is not a zero value or a negative conclusion.

A consistent comparison or a non-overlapping period change is not itself a
conflict. A conflict is surfaced only when its comparison ID remains unresolved
in one of the supplied artifacts.

## Provenance and boundaries

Each criterion carries the evidence IDs, analyst assumption names, unresolved
comparison IDs and quantitative artifact types supplied by the underlying
bridges. Company, information cutoff, reporting period, monetary unit, diluted
share count and share scale must align wherever the supplied artifacts expose
those dimensions. Franchise NAV must match the asset bridge NAV, and scenario
NAV must equal the baseline NAV plus its explicit adjustment. Company names
must match. No value is inferred for an omitted input.
The report does not select an authoritative SEC fact, resolve a conflict,
estimate liquidation or reproduction haircuts, or establish maintenance
capex, moat durability, market share, management quality or growth prospects.

External research remains required across all criteria. In particular,
franchise quality, management and governance, and growth require corroboration
beyond SEC filings. A valuation bridge can make arithmetic reproducible; it
cannot by itself prove a business-quality conclusion.
