# SEC Greenwald review bundle

`build_sec_greenwald_review_bundle` composes independent SEC review outputs
for one issuer without turning them into selected valuation inputs. It retains
the typed review objects for accession-aware fact versions, discrete-quarter
arithmetic candidates, rolling LTM candidates, capex/depreciation diagnostics,
exact-tag unusual-item leads, dimensional taxonomy assessments, exact
taxonomy-to-metric candidates, reported margin and tax-rate diagnostics,
filing-level segment/business-mix disclosure candidates and table-level segment/business-mix table leads, Greenwald valuation
input families, and optional readiness.

The readiness report also carries an `automated_inputs` coverage summary:
mapped, provisional and unmapped metric candidate counts; metric context group
count; segment candidate count; and filing review count. These are review
coverage indicators, not issuer evidence counts or valuation approvals.

The bundle validates that supplied Company Facts observations belong to one
CIK and checks any supplied readiness report against that issuer. It does not
choose a canonical fact, resolve filing amendments, adjudicate accounting
conflicts, infer missing facts as zero, classify an item as non-recurring,
estimate maintenance capex, or apply a valuation adjustment.

Dimensional taxonomy assessment, metric mapping candidates, segment disclosure
candidates, segment table indexes and readiness are passed in by the collection
flow because they require accession-scoped taxonomy, Inline XBRL contexts,
collected filing table artifacts and broader dossier/coverage inputs respectively. If any are omitted, the bundle says they
were not supplied; it does not represent that as an empty assessment or a
negative finding. Original source facts, complete source table rows/cells, filing accession, source
locators, footnote references and specialist review warnings remain available in
their nested results. No table keyword match is treated as proof of a reportable
segment, and absent table inputs are reported as unknown coverage.
