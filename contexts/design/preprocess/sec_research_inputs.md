# Join SEC facts and notes for Greenwald research

## Quick Summary

- **Purpose**: Make issuer financial-statement and note evidence easier to discover without interpreting or valuing it.
- **Read when**: Turning SEC Financial Statement and Notes archive rows into research inputs for Greenwald analysis.
- **Load next**: Read the [SEC Greenwald research-input guide](../../../docs/greenwald_research_inputs.md) and the implementation in `quantmind/preprocess/sec_research_inputs.py`.
- **Status**: Implemented as a pure transformation over the existing issuer-filtered Financial Statement and Notes collection.

## Contents

- [Joined source evidence](#joined-source-evidence)
- [Topic hints](#topic-hints)
- [Preservation and completeness](#preservation-and-completeness)
- [Boundaries](#boundaries)

## Joined source evidence

The transformation joins each NUM and TXT row to the matching SUB submission, TAG definition and DIM dimension text. It retains the original filing accession, issuer, form, filing date, reporting period, fiscal year/period, taxonomy tag/version, concept label/description, source value, unit, period end, quarter count, dimension hash/segments, record priority, archive URL and archive SHA-256.

The transformation does not convert values to Decimal or apply scaling, unit conversion, amendment consolidation, duplicate elimination, or quarter derivation. All source values remain strings exactly as delivered by the SEC archive.

## Topic hints

Topic labels are multi-label search hints derived from keywords in the taxonomy tag, label and description. They help locate asset, liability, earnings-normalization, reinvestment, franchise/growth, management/ownership, and risk/commitment evidence.

The matched keyword fragments are retained so the classification is inspectable. Unmatched records remain present with an empty topic list. The topic labels are not formal accounting classifications and must never be treated as conclusions about valuation relevance.

## Preservation and completeness

Every selected NUM/TXT row with an accession present in SUB is emitted, including alternative/duplicate observations. Facts from different archive periods remain separate. Existing dataset, collection and per-table truncation warnings are propagated. Rows without a matching submission are counted in warnings rather than silently attached to a different filing.

The index is only as complete as the configured archive periods, selected forms and parser bounds. Users should inspect warnings and consult the original filing/Inline XBRL for full context.

## Boundaries

This layer obtains and organizes evidence. It does not calculate liquidation value, reproduction value, earnings power, maintenance capex, franchise value, growth, risk or margin of safety. SEC filing facts also do not establish replacement cost, recovery value, competitive advantage, market share, customer retention or other off-filing research inputs.
