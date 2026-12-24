# Greenwald assumption cutoff integrity

Analyst assumptions used as numerical inputs to valuation bridges must share
the exact information cutoff of the underlying valuation artifact.

The asset-value bridge checks the cutoff of each assumption used to adjust an
asset mark. The EPV bridge checks the cutoff of every assumption bound to a
tax, maintenance-capex, capitalization-rate, net-debt or diluted-share input.
A stale or future-dated assumption is rejected rather than silently mixed into
a point-in-time valuation.

This does not prove that an assumption is economically correct. It makes the
information set explicit and prevents anachronistic inputs from being treated
as contemporaneous with the filing-derived baseline.
