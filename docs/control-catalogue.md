# Control catalogue

Written before any control was coded, and before the seeded error list was looked at in
detail. I knew the extracts were messy in the ordinary ways a hand-run export is messy. I did
not write these against a list of planted errors, because a control suite tuned to a known
answer key measures nothing.

Some of the controls below never fire against this data set. That is expected. A catalogue
that only contains controls which fail is a catalogue written backwards from the failures.

Thresholds are stated here and read by `src/controls.py`. If a threshold changes it changes
in one place and this file is the record of why it was set where it was.

Severity drives escalation, not correction. High goes back to the source team the same day.
Medium is corrected in the pack with a note. Low is logged and reviewed at quarter end.

---

## Input integrity

### CTL-01 Header shape
Tests that every expected canonical column exists after normalisation, and records every
rename applied to get there.
Why: the export is run by hand and the header style follows the operator. A column silently
missing produces a pack built on a subset of the data.
Threshold: any missing canonical column fails.
Severity: high.
On failure: the pack cannot be built for that month. Go back to the source team for a re-run.

### CTL-02 Entity key hygiene
Tests that entity keys carry no leading or trailing whitespace and no case variation.
Why: an untrimmed key does not group. One counterparty splits into two, both halves look
understated, and nothing in the totals looks obviously wrong.
Threshold: any key where `value != value.strip()` fails. Any key that is not upper case fails.
Severity: high.
On failure: normalise in the loader, log the row, and raise it with the source team so the
export stops producing it.

### CTL-03 Numeric type integrity
Tests that every amount field parses as a number without needing character removal.
Why: an amount written as text with thousands separators is skipped by a spreadsheet SUM
rather than rejected by it. The total comes out low and nothing complains.
Threshold: any amount string containing a character outside digits, one decimal point and a
leading minus fails.
Severity: high.
On failure: coerce, log the original string, and check whether the manual pack for that month
understated the entity.

### CTL-04 Duplicate facility rows
Tests that (entity, facility type) is unique inside a month.
Why: extracts get appended twice when a job is re-run. The duplicate inflates the entity and
the portfolio.
Threshold: any (entity, facility type) appearing more than once fails.
Severity: high.
On failure: drop to one row only if the duplicate is exact. If the two rows differ, neither
can be trusted and the source team decides which is right.

### CTL-05 As-of date agrees with the reporting period
Tests that every as-of date equals the month end of the period being reported.
Why: a stale extract or a mistyped year produces a pack that reports the wrong month while
looking completely normal.
Threshold: any as-of date not equal to the period month end fails.
Severity: high.
On failure: stop. Do not correct the date. The data behind it is from another period and has
to be re-pulled.

### CTL-06 Date parse coverage
Tests that every date string parses under the format declared for that month.
Why: a single unparseable string in a column usually means the format changed and the rest of
the column is being read wrong.
Threshold: any unparseable date string fails.
Severity: high.
On failure: confirm the format with the source system owner before parsing anything.

### CTL-07 Mandatory field completeness
Tests that entity id, facility type, currency and amount are populated on every row.
Why: a blank key row lands in the pack as an unattributed number.
Threshold: any blank or whitespace-only value in a mandatory field fails.
Severity: medium.
On failure: hold the row out of the totals and query it.

### CTL-08 Sign convention on drawn exposure
Tests that drawn exposure is not negative.
Why: a sign flip nets against the rest of the portfolio, so the total falls and no single
number looks wrong. Credit exposure on these facility types cannot be negative.
Threshold: any exposure amount below zero fails.
Severity: high.
On failure: query the facility. Do not flip the sign back, since a negative may mean a credit
balance that belongs in a different report entirely.

### CTL-09 Amount magnitude bounds
Tests that a single facility exposure sits within a plausible range.
Why: a decimal shift or a units mix-up, thousands against units, shows up as an order of
magnitude rather than as a small difference.
Threshold: any facility exposure with an absolute value above 2,000,000,000 or below 1,000
fails.
Severity: medium.
On failure: check the units on the source extract before anything else.

### CTL-10 Rating domain
Tests that the rating value sits inside the permitted scale.
Why: a value outside the scale means the reference feed changed and the risk-weighted
grouping downstream is wrong.
Threshold: values outside AAA, AA, A, BBB, BB, B, CCC, CC, C, D, NR fail.
Severity: low.
On failure: log it and refresh the rating mapping.

### CTL-11 Currency domain
Tests that the currency code is one the pack knows how to handle.
Why: an unexpected currency silently joins a total that has no conversion applied.
Threshold: values outside INR and USD fail.
Severity: medium.
On failure: hold the rows and confirm the conversion treatment before including them.

---

## Reconciliation

### CTL-12 Detail ties to summary by entity
Tests that the sum of the facility rows for an entity equals the total stated on the summary
extract for that entity.
Why: this is the control the whole pack rests on. If the detail does not add to the summary,
one of the two is wrong and every number derived from either is suspect.
Threshold: absolute difference above 1.00 currency unit fails. That allows for rounding at
two decimal places and nothing more.
Severity: high.
On failure: identify which side moved. A detail-side break is usually a duplicate or a missing
facility. A summary-side break is usually a stale total that was not refreshed.

### CTL-13 Detail ties to summary at portfolio level
Tests the same thing on the grand total.
Why: entity-level breaks can offset. A portfolio tie that holds while entity ties break tells
you the error is a reclassification between entities rather than a missing amount.
Threshold: absolute difference above 100.00 currency units fails.
Severity: high.
On failure: read alongside CTL-12 rather than on its own.

### CTL-14 Entity population against the prior month
Tests that every entity present last month is present this month.
Why: an entity dropping out of an extract is the failure that hides best. Nothing in the file
is wrong. The exposure is just not there, and the portfolio total falls by an amount nobody
attributes to anything.
Threshold: any prior-month entity absent this month fails.
Severity: high.
On failure: confirm whether the relationship actually closed. If it did not, the extract
filter is wrong and the month has to be re-pulled.

### CTL-15 New entity without a prior-month record
Tests for entities appearing this month that were not there last month.
Why: genuine new business looks the same in the data as a mis-keyed entity id.
Threshold: any entity present this month and absent last month fails.
Severity: medium.
On failure: check against onboarding. No onboarding record means the key is wrong.

### CTL-16 Reference data completeness
Tests that every entity in the exposure extract has a matching limit record.
Why: an exposure with no limit is an exposure nobody is monitoring, and it is invisible to
every utilisation report.
Threshold: any exposure entity with no limit record fails.
Severity: high.
On failure: escalate the same day. This is a monitoring gap, not a reporting defect.

---

## Analytical

### CTL-17 Period-over-period movement
Tests entity-level exposure movement against the prior month.
Why: large movements are not errors by themselves. They need an explanation recorded against
them, and the ones with no explanation are usually errors.
Threshold: movement above 15% of the prior month AND above 50,000,000 in absolute terms. Both
have to hold, because 15% of a small exposure is noise and 50 million on a large book is
ordinary drawdown.
Severity: medium.
On failure: record a root cause. A movement that cannot be explained becomes a high.

### CTL-18 Limit utilisation
Tests aggregate exposure against the aggregate limit.
Why: this is the one number in the pack that a credit officer acts on directly.
Threshold: utilisation above 100% fails. Above 90% is reported but does not fail.
Severity: high.
On failure: goes to the relationship manager and the credit officer the same day, whether or
not the underlying data is later found to be wrong.
