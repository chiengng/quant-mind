# SEC Greenwald rolling LTM candidates

`build_sec_greenwald_ltm_candidates` assembles rolling four-quarter
arithmetic candidates from reported Q1 facts and the discrete Q2/Q3/Q4
candidates produced by `derive_sec_discrete_quarter_candidates`.

## Contract

- Q1 observations must be reported duration facts with eligible 10-Q/10-Q/A
  accession and filing provenance.
- Q2, Q3 and Q4 observations use the source-paired discrete-quarter candidates;
  Q4 is the FY fact less the Q3 YTD fact.
- Four quarters must follow the issuer's reported fiscal-year/quarter labels,
  have contiguous dates, share the exact issuer, taxonomy, tag and unit, and
  span a plausible four-quarter duration.
- Every filing-version pairing is retained. If the resulting LTM amounts
  differ, all affected candidates are marked conflicting.
- Each LTM candidate retains its four quarter observations, and each quarter
  observation retains the original SEC facts and any discrete-quarter
  candidate that produced it.

## Deliberate limits

No amendment or duplicate is adjudicated, no fact version is selected, and
multiple LTM windows are not ranked. Units are not converted, partial periods
are not annualized, and fiscal periods are not inferred from calendar dates.
Missing Q1 or incomplete quarter sequences mean LTM coverage is unknown, not
zero or evidence that the issuer has no LTM results.


The rolling LTM builder is intended for duration-based flow metrics. It does
not sum instant balance-sheet observations, derive balance-sheet averages, or
infer fiscal calendars. The resulting LTM amount remains a candidate for
subsequent metric mapping and analyst review; it is not automatically used as
earnings power or owner earnings.
