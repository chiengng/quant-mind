# Normalize Greenwald accounting inputs with provenance

## Quick Summary

- **Purpose**: Record reported accounting inputs, signed analyst adjustments and unresolved source comparisons without hiding judgment.
- **Read when**: Preparing selected reported values and normalization adjustments for asset-value or earnings-power assessment.
- **Load next**: Read the [Greenwald valuation guide](../../../docs/greenwald_valuation.md) and [validation architecture](greenwald_validation.md).
- **Status**: Implemented as frozen knowledge contracts. SEC fact selection and accounting classification remain explicit analyst responsibilities.

## Contents

- [Model contract](#model-contract)
- [Provenance rules](#provenance-rules)
- [Boundaries](#boundaries)
- [Validation](#validation)

## Model contract

`GreenwaldAccountingNormalization` groups selected `GreenwaldNormalizedMetric` values for one company. Each metric retains its reported value, unit, period, selected dossier evidence IDs, selection rationale and signed adjustments. Each adjustment must use the same unit and period as its metric. `normalized_value` is the reported value plus the explicit adjustment amounts, calculated with `Decimal`.

Each `GreenwaldAccountingAdjustment` must cite dossier evidence, an attached analyst assumption, or both. Unresolved comparison candidate IDs remain attached to the normalization; they are not silently resolved by selecting a value.

## Provenance rules

- Every selected metric must cite one or more attached evidence references.
- Every adjustment must cite attached evidence or an attached analyst assumption.
- A selection rationale is mandatory, even when only one source observation is selected.
- Metric keys (name, period, unit), evidence IDs, assumption names and unresolved comparison IDs must be unique.
- The original reported value is preserved separately from the normalized value.

## Boundaries

The model does not infer economic meaning from XBRL tags, select the latest amendment, reconcile conflicting facts, infer maintenance capex, or decide whether an adjustment is truly non-recurring. Those decisions require explicit analyst review and source evidence. It is an auditable input artifact, not an automated accounting opinion.

## Validation

Offline tests cover Decimal normalization, separate reported/normalized values, adjustment provenance, unattached evidence rejection, round-trip serialization and unresolved comparison retention.
