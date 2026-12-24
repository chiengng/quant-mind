# Greenwald franchise-value comparison

`build_greenwald_franchise_value_analysis` calculates the difference between
normalized no-growth earnings-power equity value and reproduction net asset
value:

`franchise value = EPV equity value - reproduction net asset value`.

Preferred claims are deducted from the EPV equity value as well as from
reproduction NAV so both sides are compared on a common-equity basis. It also
calculates the corresponding per-share difference and carries the evidence IDs, analyst assumption names and unresolved comparison IDs from
both inputs. To avoid comparing incompatible cases, the builder requires the
same company, information cutoff, reporting period, currency unit and diluted-share basis. The
analysis retains the explicit diluted-share scale and validates it against
the monetary unit (for example, USD millions with million shares). The asset
case must use reproduction value and identify the business as viable.

A positive residual is a calculated candidate franchise value, not proof of
a moat, competitive advantage or durability. The calculation does not infer
replacement costs, sustainable earnings, future growth or investment
attractiveness. Those remain separate research judgments.
