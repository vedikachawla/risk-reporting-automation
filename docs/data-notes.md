# Data notes

Everything here was read off the files in `data/extracts/` after running `python src/generate_extracts.py`. Column names are copied exactly, case and spacing included. Nothing in this file was typed from memory.

The extracts are generated, not sourced. Seed 4207, six months from 202601 to 202606, 18 CSVs. No external data goes into this repo.

## Files on disk

```
exposures_202601.csv           2605 bytes   41 data rows
exposures_202602.csv           2417 bytes   38 data rows
exposures_202603.csv           2453 bytes   38 data rows
exposures_202604.csv           2599 bytes   41 data rows
exposures_202605.csv           2351 bytes   37 data rows
exposures_202606.csv           2467 bytes   39 data rows
limits_202601.csv               538 bytes   12 data rows
limits_202602.csv               538 bytes   12 data rows
limits_202603.csv               550 bytes   12 data rows
limits_202604.csv               538 bytes   12 data rows
limits_202605.csv               538 bytes   12 data rows
limits_202606.csv               538 bytes   12 data rows
summary_202601.csv              726 bytes   13 data rows
summary_202602.csv              677 bytes   12 data rows
summary_202603.csv              631 bytes   11 data rows
summary_202604.csv              726 bytes   13 data rows
summary_202605.csv              623 bytes   11 data rows
summary_202606.csv              670 bytes   12 data rows
```

## Header names, exactly as written

The export is run by hand and the header style follows whoever ran it. Anything reading these files has to normalise first.

- `exposures_202601.csv`: 'entity_id', 'entity_name', 'facility_type', 'currency', 'exposure_amount', 'as_of_date', 'rating'
- `exposures_202602.csv`: 'entity_id', 'entity_name', 'facility_type', 'currency', 'exposure_amount', 'as_of_date', 'rating'
- `exposures_202603.csv`: 'Entity ID', 'Entity Name', 'Facility Type', 'Currency', 'Exposure Amount', 'As Of Date', 'Rating'
- `exposures_202604.csv`: 'entity_id', 'entity_name', 'facility_type', 'currency', 'exposure_amt', 'as_of_date', 'rating'
- `exposures_202605.csv`: 'EntityID', 'EntityName', 'FacilityType', 'Currency', 'ExposureAmount', 'AsOfDate', 'Rating'
- `exposures_202606.csv`: ' entity_id', ' entity_name', ' facility_type', ' currency', ' exposure_amount', ' as_of_date', ' rating'
- `limits_202601.csv`: 'entity_id', 'limit_amount', 'limit_type', 'review_date'
- `limits_202602.csv`: 'entity_id', 'limit_amount', 'limit_type', 'review_date'
- `limits_202603.csv`: 'entity_id', 'limit_amount', 'limit_type', 'review_date'
- `limits_202604.csv`: 'entity_id', 'limit_amount', 'limit_type', 'review_date'
- `limits_202605.csv`: 'entity_id', 'limit_amount', 'limit_type', 'review_date'
- `limits_202606.csv`: 'entity_id', 'limit_amount', 'limit_type', 'review_date'
- `summary_202601.csv`: 'entity_id', 'entity_name', 'total_exposure', 'as_of_date'
- `summary_202602.csv`: 'entity_id', 'entity_name', 'total_exposure', 'as_of_date'
- `summary_202603.csv`: 'Entity ID', 'Entity Name', 'Total Exposure', 'As Of Date'
- `summary_202604.csv`: 'entity_id', 'entity_name', 'total_exposure', 'as_of_date'
- `summary_202605.csv`: 'entity_id', 'entity_name', 'total_exposure', 'as_of_date'
- `summary_202606.csv`: 'entity_id', 'entity_name', 'total_exposure', 'as_of_date'

`exposures_202604.csv` shortens the amount column to `exposure_amt`. That one cannot be guessed from a rule, so `src/reconcile.py` carries an explicit alias map and logs every rename it applies.

## Canonical names used downstream

After normalisation every exposure frame has: `entity_id`, `entity_name`, `facility_type`, `currency`, `exposure_amount`, `as_of_date`, `rating`. Summary frames have `entity_id`, `entity_name`, `total_exposure`, `as_of_date`. Limit frames have `entity_id`, `limit_amount`, `limit_type`, `review_date`.

## Date formats by month

| month | format in the file | example string |
|---|---|---|
| 202601 | `%Y-%m-%d` | 2026-01-31 |
| 202602 | `%d/%m/%Y` | 28/02/2026 |
| 202603 | `%d-%b-%Y` | 31-Mar-2026 |
| 202604 | `%Y-%m-%d` | 2026-04-30 |
| 202605 | `%m/%d/%Y` | 05/31/2026 |
| 202606 | `%d.%m.%Y` | 30.06.2026 |

202602 is day-first and 202605 is month-first. Every real date in the set falls on a month end, so the day is always above 12 and the two never actually collide. That is luck, not a guarantee.

TO VERIFY: in a real feed the date format has to come from the source system contract, not from looking at the file. The format map in `src/reconcile.py` is hardcoded and would need replacing with something the upstream team signs off on.

## Row counts and key behaviour

| month | exposure rows | distinct entity keys raw | after strip | summary rows | amounts with a comma | amounts with a minus |
|---|---|---|---|---|---|---|
| 202601 | 41 | 14 | 13 | 13 | 2 | 1 |
| 202602 | 38 | 13 | 12 | 12 | 1 | 1 |
| 202603 | 38 | 12 | 11 | 11 | 1 | 1 |
| 202604 | 41 | 15 | 13 | 13 | 2 | 1 |
| 202605 | 37 | 12 | 11 | 11 | 1 | 1 |
| 202606 | 39 | 13 | 12 | 12 | 1 | 0 |

The gap between the raw and stripped key counts is trailing whitespace on the entity key. Group by the raw key and an entity splits into two.

## Value domains

- `facility_type`: ['LC', 'OD', 'TL', 'WC'], meaning term loan, working capital, letter of credit, overdraft
- `currency`: `INR` and `USD`. No conversion happens anywhere in this repo, so the totals mix units. See the limitation note in the README.
- `rating`: `A`, `B`, `BB`, `BBB`, plus `NR` on rows that carry an entity id with no limit record
- `limit_type`: `aggregate` only

## The answer key

`data/seeded_errors.json` holds 50 entries with `id`, `month`, `type`, `entity_id`, `facility_type` and `description`. The generator re-reads the written CSVs and asserts each one is really there before it exits. Every (month, entity_id) pair in the key is unique, which is what makes the catch rate countable without a fudge.

## Open items

Things I could not check here, so they need confirming on your own machine before the claims
around them are treated as settled.

TO VERIFY: the date format map in `src/reconcile.py` was written from looking at the files. In a
real feed it has to come from the source system contract. Every date in this set falls on a
month end so the day is always above 12 and the day-first and month-first months never collide,
which is luck rather than a property you can rely on.

TO VERIFY: this ran on pandas 3.0.2. `requirements.txt` says `pandas>=2.0` because nothing here
uses a 3.0 feature on purpose, but I did not install pandas 2.x and run against it. Either test
it or tighten the pin.

TO VERIFY: the workbook was recalculated and inspected under LibreOffice, not Excel. The
formulas evaluate with no errors and the conditional formatting, frozen panes and number
formats all read back correctly from the saved file. Whether Excel renders the conditional
formatting the same way is unconfirmed. Open one pack in Excel and look.

TO VERIFY: the runtime in `results/timing.json` was measured in a container with no other load.
It is a relative figure. If you want to quote a before-and-after, time yourself building one
month of this pack by hand first, because there is no manual baseline in this repo and the
README makes no comparison claim without one.
