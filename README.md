# Which errors get through a hand-built risk pack, and how many does a control suite catch?

I planted 50 known errors across six months of counterparty exposure extracts, wrote a
control catalogue before looking at any of them, then scored the controls against the answer
key. The suite caught 50 of 50. It also raised 16 exceptions that were not planted
errors, and that second number turned out to be the more interesting one.

## What I found

| | number | comes from |
|---|---|---|
| errors seeded | 50 | `data/seeded_errors.json` |
| errors caught | 50 | `results/catch_rate.json` |
| errors missed | 0 | `results/catch_rate.json` |
| controls written | 18 | `docs/control-catalogue.md` |
| controls that never fired in six months | 6 | `results/run_summary.json` |
| exceptions raised in total | 109 | `results/run_summary.json` |
| of those, high severity | 77 | `results/run_summary.json` |
| false positives at entity level | 16 | `results/catch_rate.json` |
| false positives following a seeded error on the same entity last month | 14 | `results/catch_rate.json` |
| seeded errors resting on a single control | 27 | `results/catch_rate.json` |
| exposure rows read across six months | 234 | `results/run_summary.json` |
| normalisations logged | 59 | `results/run_summary.json` |
| one month end to end | 0.186 seconds | `results/timing.json` |

![Seeded errors caught against missed by type](outputs/plots/catch_rate.png)

Nothing was missed, and I want to be careful about how much that is worth. An exception counts
as a catch when it lands on the same entity and the same month as a seeded error. I seeded one
error per entity-month, so the mapping is one to one and nothing is double counted, but the rule
still credits a catch when a control fired for a reason adjacent to the actual defect. So I
measured that too. Zero of the 50 rest on the movement threshold alone, which is the one control
broad enough to flag an entity without saying anything about what is wrong with it. Every seeded
error was picked up by a control that names the defect.

| error type | seeded | caught | controls that fired |
|---|---|---|---|
| number as text | 8 | 8 | CTL-03 |
| duplicate row | 7 | 7 | CTL-04, CTL-12, CTL-17, CTL-18 |
| whitespace key | 7 | 7 | CTL-02, CTL-17 |
| wrong year date | 6 | 6 | CTL-05 |
| detail summary break | 6 | 6 | CTL-12, CTL-17 |
| sign flip | 5 | 5 | CTL-08, CTL-12, CTL-17 |
| missing entity | 4 | 4 | CTL-14, CTL-17 |
| unmapped entity | 4 | 4 | CTL-15, CTL-16 |
| stale asof date | 3 | 3 | CTL-05 |

The fragile part is on the right of that table. 27 of the 50 errors were caught by exactly
one control, so if that control is removed or its threshold moved, the error goes straight
through. Numbers stored as text ride entirely on CTL-03. Both date defects ride entirely on
CTL-05. That is the honest weakness of the suite and it does not show up anywhere in the catch
rate.

![Exceptions by control by month](outputs/plots/exception_trend.png)

The 16 false positives split by control as CTL-14 3, CTL-15 3, CTL-17 8, CTL-18 2. None of them are noise. 14 land on an
entity that had a seeded error the month before, which is last month's error washing back out
through the movement comparison. A duplicated row inflates January, so February shows a fall
that nobody caused. The remaining two are both the same counterparty in the same month, and
they are a drawdown I built into the generator on purpose, a 1.35 factor applied to one
counterparty, which lands as a +32.2 percent entity movement after the ordinary drift and takes
that counterparty to 103.9 percent of its aggregate limit. A credit officer should see that.
Calling it a false positive is a limitation of my scoring rule rather than a fault in the
control.

6 of the 18 controls never fired once: CTL-01, CTL-06, CTL-07, CTL-09, CTL-10, CTL-11. I left them in. A catalogue where every
control fails is a catalogue written backwards from a known list of failures, and the point of
writing it first was to avoid exactly that.

![Portfolio movement decomposition](outputs/plots/variance_waterfall.png)

## How it works

`generate_extracts.py` builds six months of exposure detail, entity summaries and limit
records, then injects 50 errors of nine types at named entities and months. The types are
things that happen to a real reporting pack rather than random noise in a column: a facility
row written twice, a year typed one out, an amount exported as text with thousands separators,
an entity dropping out of the extract, a sign flip on a drawn facility, a summary total that
does not tie to its detail, a trailing space on a key. Before it exits, the generator re-reads
what it wrote and asserts each of the 50 is really in the file. `reconcile.py` loads a month,
normalises it and logs every change it makes with the row it touched, because a silent
normalisation and a bug look identical once the number has moved. `controls.py` is the
catalogue as 18 named functions. `build_pack.py` writes the workbook, the commentary and the
readout deck. `run_month.py` runs one month, or runs all six and scores them.

The decision that shapes the whole thing: I wrote `docs/control-catalogue.md` in full before
writing a line of `controls.py`, and before reading the answer key beyond knowing roughly how
messy the extracts were. Controls written against a known list of errors will always score
well and prove nothing. Writing the catalogue first is why six controls never fire and why I
can say the catch rate means something. The commit history follows that order.

The limitation I would raise before anyone else does: the pack adds INR and USD together with
no conversion. Every control still works, because each one compares an entity against itself or
against its own limit, and the currency is stable within an entity across months. The portfolio
total is a mixture of two units. CTL-13 and the waterfall are therefore internally consistent
but not meaningful as money, and fixing it needs a rate table that this repo does not have.

There is a second limitation worth naming. The catch rate is measured against errors I planted,
so it scores the suite against my own taxonomy of what goes wrong. A real extract will do
something I did not think of, and no control here would see it.

## Running it

From the repository root:

    pip install -r requirements.txt
    python src/generate_extracts.py
    python src/run_month.py all

That writes the extracts, runs the six months, scores them against the key and produces the
plots. For a single month:

    python src/run_month.py 202603

Tests:

    python -m pytest tests/ -q

Outputs land in `outputs/packs/` and `outputs/plots/`, and every figure quoted above is written
to `results/` by the code that computed it. The runtime is re-measured on every run, so
`results/timing.json` is the authoritative figure and the table above will drift from it by
a few hundredths of a second until the README is regenerated.
