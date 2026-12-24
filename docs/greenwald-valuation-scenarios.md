# Greenwald valuation scenarios

`build_greenwald_valuation_scenarios` evaluates fully specified analyst
scenarios against an aligned reproduction-value and earnings-power baseline.
It returns reproducible outputs per scenario without assigning probabilities
or selecting a preferred outcome.

Each scenario explicitly specifies:
- A multiplier applied to normalized operating earnings.
- Normalized tax rate and after-tax maintenance capex.
- Capitalization rate and net debt.
- An adjustment to reproduction net asset value.
- Six distinct analyst-assumption names and a written rationale.

The calculation preserves the baseline evidence IDs and the scenario's
assumption names. All baseline inputs must match on company, information
cutoff, reporting period, currency unit, diluted shares, reproduction basis and business
viability. Duplicate scenario names are rejected.

The outputs are sensitivities, not forecasts or confidence intervals. The
library does not infer a base/bull/bear probability, estimate missing
assumptions, resolve evidence conflicts, or claim that a positive franchise
value is durable. Scenario results should be reviewed alongside unresolved
source comparisons and qualitative research into competitive advantage.


Each of the six numeric scenario inputs is bound to a
`GreenwaldAnalystAssumption` with its own value, rationale, source and
information cutoff. The assumption value must numerically equal the scenario
input, and all assumption cutoffs must match the valuation baseline. Results
retain these full assumption bindings as well as their names; names alone are
not treated as proof of the underlying input.
