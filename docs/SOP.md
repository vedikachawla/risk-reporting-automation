# SOP: monthly risk pack

## 1. Purpose

This procedure produces the monthly counterparty exposure pack from the source extracts,
runs the control suite over it, and records every exception for review. It replaces the
manual assembly of the same pack in a spreadsheet.

## 2. When to run

Run on the second working day after month end, once the source team confirms the extracts
for the period are final. Running against a provisional extract produces exceptions that
are not real and wastes the source team's time.

## 3. Before you start

1. Confirm three files exist in `data/extracts/` for the period: `exposures_YYYYMM.csv`,
   `summary_YYYYMM.csv` and `limits_YYYYMM.csv`.
2. Confirm the prior month's three files are also present. Four of the controls compare
   against last month and will not run without it.
3. Confirm the date format for the period is listed in `DATE_FORMAT` in `src/reconcile.py`.
   If the source team changed the export locale, add the new format before running. Do not
   let the parser guess.

## 4. Running the pack

1. Install the requirements once per machine: `pip install -r requirements.txt`
2. From the repository root, run the month:

       python src/run_month.py 202603

3. Read the printed summary. It gives the exception count, the number of controls that
   failed, and the number of entities where the detail does not tie to the summary.
4. Collect the outputs:
   - `outputs/packs/risk_pack_YYYYMM.xlsx`, the four-tab workbook
   - `outputs/packs/variance_commentary_YYYYMM.md`, the movement write-up
   - `outputs/packs/risk_readout_YYYYMM.pptx`, the readout deck
   - `results/exceptions_YYYYMM.csv`, the exception log
   - `results/normalisations_YYYYMM.csv`, every change the loader made to the raw data

Note on the workbook: openpyxl writes formulas without a stored result, so Excel computes
them when you open the file. If you feed the workbook to another script instead of opening
it, the formula cells read as empty until something has recalculated them.

## 5. What each control tests

The full statement of each control, its threshold and the reasoning behind it is in
`docs/control-catalogue.md`. Short form:

| Control | Tests |
|---|---|
| CTL-01 | every expected column is present after header normalisation |
| CTL-02 | entity keys carry no stray whitespace or case variation |
| CTL-03 | amount fields are numeric rather than text |
| CTL-04 | each entity and facility pair appears once |
| CTL-05 | the as-of date is the reporting month end |
| CTL-06 | every date string parses under the declared format |
| CTL-07 | mandatory fields are populated |
| CTL-08 | drawn exposure is not negative |
| CTL-09 | a single facility exposure is within a plausible range |
| CTL-10 | the rating is on the permitted scale |
| CTL-11 | the currency is one the pack handles |
| CTL-12 | detail adds to the summary for each entity |
| CTL-13 | detail adds to the summary across the portfolio |
| CTL-14 | no entity present last month has dropped out |
| CTL-15 | no entity has appeared without a prior month record |
| CTL-16 | every exposure entity has a limit record |
| CTL-17 | movement against last month is inside threshold |
| CTL-18 | aggregate exposure is inside the aggregate limit |

## 6. When a control fails

1. Open `results/exceptions_YYYYMM.csv`. Work the high severity rows first. Every row names
   the control, the entity, what was observed and what was expected.
2. Match the exception to one of the four responses below.

   **Data defect at source.** CTL-02, CTL-03, CTL-04, CTL-05, CTL-06 and CTL-07. The file is
   wrong. Record the exception, tell the source system team the same day, and ask for a
   re-run. Do not correct the file by hand. A hand correction is invisible next month.

   **Reconciliation break.** CTL-12 and CTL-13. Establish which side moved before anything
   else. Compare the detail total against last month and the summary total against last
   month. The side that jumped is the side that is wrong. If both moved, treat it as a data
   defect and go back to source.

   **Population change.** CTL-14, CTL-15 and CTL-16. Check the entity against the onboarding
   and closure records before assuming an error. A genuine closure is not an exception, it is
   a fact that needs a note in the commentary. An entity with no limit record is a monitoring
   gap and goes to credit the same day.

   **Analytical flag.** CTL-17 and CTL-18. These are not data errors. A movement over
   threshold needs a written explanation in the commentary, and a limit breach goes to the
   credit officer whether or not the underlying data later turns out to be wrong.

3. Record what you did against the exception. An exception closed with no note is the same
   as an exception nobody looked at.
4. Re-run the month after the source team supplies a corrected extract. Keep the original
   exception log. The point of the log is the trend, and deleting the bad month destroys it.

## 7. Escalation

| Situation | Goes to | Timing |
|---|---|---|
| Any high severity data defect | source system team, copy to your line manager | same day |
| Reconciliation break you cannot attribute to one side | head of portfolio reporting | same day |
| Entity with exposure and no limit record | credit officer | same day |
| Limit utilisation above 100% | relationship manager and credit officer | same day |
| Movement over threshold with no explanation | relationship manager | before the pack is signed |
| Rating or currency outside the permitted set | reference data team | within two working days |
| Anything unresolved when the pack is due | head of portfolio reporting, with the pack issued and the exception noted on the face of it | at issue |

Issue the pack with the exception disclosed rather than holding it. A pack that arrives late
helps nobody. A pack that arrives on time with a known break named on it lets the reader
decide how much weight to put on the affected numbers.

## 8. Records to keep

Keep the exception log, the normalisation log and the workbook for each month. The
normalisation log matters most in an audit, because it is the only record of what the code
changed between the raw extract and the reported number.
