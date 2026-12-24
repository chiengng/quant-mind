# SEC Greenwald review bundle

`build_sec_greenwald_review_bundle` composes independent SEC review outputs
for one issuer without turning them into selected valuation inputs. It retains
the typed review objects for accession-aware fact versions, discrete-quarter
arithmetic candidates, capex/depreciation diagnostics, exact-tag unusual-item
leads, optional dimensional taxonomy assessments, and optional Greenwald
readiness.

The bundle validates that supplied Company Facts observations belong to one
CIK and checks any supplied readiness report against that issuer. It does not
choose a canonical fact, resolve filing amendments, adjudicate accounting
conflicts, infer missing facts as zero, classify an item as non-recurring,
estimate maintenance capex, or apply a valuation adjustment.

Dimensional taxonomy assessment and readiness are passed in by the caller
because they require filing-level Inline XBRL/taxonomy evidence and the broader
dossier/coverage inputs respectively. If either is omitted, the bundle says it
was not supplied; it does not represent that as an empty assessment or a
negative finding. Original source facts and specialist review warnings remain
available in their nested results.
