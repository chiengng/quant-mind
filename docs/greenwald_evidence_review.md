# Greenwald normalization evidence review

`build_greenwald_evidence_review` binds source-period comparisons to an
existing `GreenwaldAccountingNormalization`. Every observation must cite an
evidence ID already attached to the normalization. The review retains the
observations and pairwise comparison results rather than reducing them to a
single score.

Same-period conflicting values and non-comparable periods are added to the
normalization's unresolved comparison IDs. Equal values and changes across
non-overlapping periods remain visible in the review but do not become
unresolved conflicts. Existing unresolved IDs are preserved.

This layer does not choose the authoritative SEC fact, infer restatement
lineage or explain economic changes. Analysts must resolve conflicts explicitly
and retain their selection rationale in the normalized metric.
