# Greenwald evidence comparison

The evidence comparison utility separates three concepts that should not be
collapsed into one contradiction flag:

- **Conflict:** the same metric, unit and exact reporting period has different
  values across observations. This triggers source-selection or restatement
  review; it does not automatically decide which value is authoritative.
- **Period change:** the same metric and unit has values for different,
  non-overlapping periods. The signed and percentage changes are descriptive
  only; a change in reported performance is not a contradiction.
- **Not comparable:** periods overlap with different duration boundaries, or
  one observation is an instant while the other is a duration.

Exact-period observations with equal values are marked consistent. Different
metric names and units are not compared. Evidence IDs must be unique. This
pairwise primitive intentionally avoids guessing accounting equivalence,
restatement lineage, fiscal-year alignment or economic causes for changes.
