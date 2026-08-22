"""Runs the pack for one month, or runs all six and scores the controls against the key.

    python src/run_month.py 202603
    python src/run_month.py all

Matching rule for the score: an exception is matched to a seeded error on entity and
period. Every (month, entity) pair in the answer key is unique, so that mapping is one to
one and no error can be counted twice. Portfolio-level exceptions carry no entity, so they
are counted and reported on their own rather than folded into either side.
"""

import json
import sys
import time
from collections import Counter, defaultdict
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd

import build_pack
import controls
import reconcile
from reconcile import MONTHS

ROOT = Path(__file__).resolve().parents[1]
RESULTS = ROOT / "results"
PLOTS = ROOT / "outputs" / "plots"
KEY_PATH = ROOT / "data" / "seeded_errors.json"


def run_one(month, write_files=True):
    ctx = controls.build_context(month)
    exceptions, results = controls.run_controls(ctx)

    previous = reconcile.prior_month(month)
    if previous is None:
        variance = pd.DataFrame(columns=["entity_id", "like_for_like", "added", "removed",
                                         "current", "prior", "change", "pct_change",
                                         "breach", "root_cause"])
    else:
        prior_data = reconcile.load_month(previous)
        variance = reconcile.decompose_movement(ctx["exposures"], prior_data["exposures"])
        variance = reconcile.attach_root_cause(variance, exceptions)

    if write_files:
        RESULTS.mkdir(exist_ok=True)
        exceptions.to_csv(RESULTS / f"exceptions_{month}.csv", index=False)
        results.to_csv(RESULTS / f"controls_{month}.csv", index=False)
        variance.to_csv(RESULTS / f"variance_{month}.csv", index=False)
        ctx["normalisations"].to_csv(RESULTS / f"normalisations_{month}.csv", index=False)
        build_pack.build_month(month, ctx, exceptions, results, variance)

    return ctx, exceptions, results, variance


def print_month_summary(month, ctx, exceptions, results, variance):
    failed = results[~results["passed"]]
    high = int((exceptions["severity"] == "high").sum())
    print(f"{month}")
    print(f"  {len(ctx['exposures'])} exposure rows, {len(ctx['normalisations'])} "
          f"normalisations logged")
    print(f"  {len(failed)} of {len(results)} controls failed, {len(exceptions)} exceptions, "
          f"{high} high severity")
    print(f"  {int((~ctx['tie']['ties']).sum())} entities where detail does not tie to summary")
    if len(variance):
        print(f"  {int(variance['breach'].sum())} movements over threshold")
    for r in failed.itertuples():
        print(f"    {r.control_id} {r.control_name:44s} {r.exception_count}")


def score_against_key(all_exceptions):
    key = json.loads(KEY_PATH.read_text())
    assert len(key) == 50, f"answer key holds {len(key)}, expected 50"

    entity_level = all_exceptions[all_exceptions["entity_id"] != controls.PORTFOLIO]
    raised = defaultdict(set)
    for r in entity_level.itertuples():
        raised[(r.entity_id, r.period)].add(r.control_id)

    caught, missed = [], []
    for entry in key:
        hit = raised.get((entry["entity_id"], entry["month"]))
        record = dict(entry)
        record["controls_that_fired"] = sorted(hit) if hit else []
        (caught if hit else missed).append(record)

    seeded_pairs = {(e["entity_id"], e["month"]) for e in key}
    false_positives = []
    for r in entity_level.itertuples():
        if (r.entity_id, r.period) in seeded_pairs:
            continue
        previous = reconcile.prior_month(r.period)
        false_positives.append({
            "control_id": r.control_id, "entity_id": r.entity_id, "period": r.period,
            "observed_value": str(r.observed_value),
            "same_entity_seeded_last_month": bool(
                previous and (r.entity_id, previous) in seeded_pairs),
        })
    echoes = sum(1 for f in false_positives if f["same_entity_seeded_last_month"])

    by_type = {}
    for entry in key:
        kind = entry["type"]
        by_type.setdefault(kind, {"seeded": 0, "caught": 0, "missed": 0,
                                  "controls_that_fired": Counter()})
        by_type[kind]["seeded"] += 1
    for entry in caught:
        by_type[entry["type"]]["caught"] += 1
        for control_id in entry["controls_that_fired"]:
            by_type[entry["type"]]["controls_that_fired"][control_id] += 1
    for entry in missed:
        by_type[entry["type"]]["missed"] += 1
    for stats in by_type.values():
        stats["controls_that_fired"] = dict(stats["controls_that_fired"])

    portfolio = all_exceptions[all_exceptions["entity_id"] == controls.PORTFOLIO]

    # A 100% headline is worth almost nothing if the only thing that fired was the movement
    # threshold, which says look at this entity rather than saying what is wrong with it.
    # Tried grouping the tie-out controls in here too and it read as a weakness when it is
    # not: CTL-12 is the control written for a summary break, so catching one is the point.
    only_movement = [e["id"] for e in caught if set(e["controls_that_fired"]) == {"CTL-17"}]
    single_control = [e["id"] for e in caught if len(e["controls_that_fired"]) == 1]

    return {
        "seeded_total": len(key),
        "caught": len(caught),
        "missed": len(missed),
        "catch_rate": round(len(caught) / len(key), 4),
        "caught_only_by_movement_control": only_movement,
        "caught_by_one_control_only": single_control,
        "entity_level_exceptions": int(len(entity_level)),
        "portfolio_level_exceptions": int(len(portfolio)),
        "false_positive_count": len(false_positives),
        "false_positives_after_a_seeded_error_on_the_same_entity": echoes,
        "false_positives_by_control": dict(Counter(f["control_id"] for f in false_positives)),
        "by_type": by_type,
        "missed_detail": missed,
        "false_positives": false_positives,
        "matching_rule": ("an exception matches a seeded error when entity and period agree; "
                          "every (month, entity) pair in the key is unique"),
    }


def plot_exception_trend(all_results):
    pivot = (all_results[all_results["exception_count"] > 0]
             .pivot_table(index="period", columns="control_id", values="exception_count",
                          aggfunc="sum", fill_value=0)
             .sort_index())
    figure, axis = plt.subplots(figsize=(10, 5.5))
    palette = plt.get_cmap("tab20")
    bottom = [0] * len(pivot)
    for index, control_id in enumerate(pivot.columns):
        values = pivot[control_id].tolist()
        axis.bar(pivot.index, values, bottom=bottom, label=control_id,
                 color=palette(index % 20))
        bottom = [b + v for b, v in zip(bottom, values)]
    axis.set_ylabel("Exceptions raised")
    axis.set_title("Exceptions by control by month")
    axis.legend(ncol=4, fontsize=8)
    figure.tight_layout()
    figure.savefig(PLOTS / "exception_trend.png", dpi=140)
    plt.close(figure)


def plot_variance_waterfall(variance, month):
    parts = [("Prior month", variance["prior"].sum() / 1e9, "base"),
             ("Like for like", variance["like_for_like"].sum() / 1e9, "step"),
             ("Facilities added", variance["added"].sum() / 1e9, "step"),
             ("Facilities removed", variance["removed"].sum() / 1e9, "step"),
             ("This month", variance["current"].sum() / 1e9, "base")]

    figure, axis = plt.subplots(figsize=(9, 5.5))
    running = 0.0
    ceiling = 0.0
    for index, (label, value, kind) in enumerate(parts):
        if kind == "base":
            axis.bar(index, value, color="#1F3864")
            running = value
            axis.text(index, value + 0.15, f"{value:,.2f}", ha="center", va="bottom",
                      fontsize=9)
            ceiling = max(ceiling, value)
        else:
            colour = "#2E7D32" if value >= 0 else "#9C0006"
            axis.bar(index, value, bottom=running, color=colour)
            top = running + value
            axis.text(index, max(running, top) + 0.15, f"{value:+,.2f}", ha="center",
                      va="bottom", fontsize=9)
            ceiling = max(ceiling, running, top)
            running = top
    axis.set_ylim(0, ceiling * 1.18)
    axis.set_xticks(range(len(parts)))
    axis.set_xticklabels([p[0] for p in parts], fontsize=9)
    axis.set_ylabel("Exposure, billions")
    axis.set_title(f"Portfolio movement into {month}")
    figure.tight_layout()
    figure.savefig(PLOTS / "variance_waterfall.png", dpi=140)
    plt.close(figure)


def plot_catch_rate(score):
    types = sorted(score["by_type"], key=lambda t: -score["by_type"][t]["seeded"])
    caught = [score["by_type"][t]["caught"] for t in types]
    missed = [score["by_type"][t]["missed"] for t in types]

    figure, axis = plt.subplots(figsize=(9, 5.5))
    axis.barh(types, caught, color="#2E7D32", label="caught")
    axis.barh(types, missed, left=caught, color="#9C0006", label="missed")
    for index, (c, m) in enumerate(zip(caught, missed)):
        axis.text(c + m + 0.08, index, f"{c}/{c + m}", va="center", fontsize=9)
    axis.set_xlim(0, max(c + m for c, m in zip(caught, missed)) * 1.15)
    axis.set_xlabel("Seeded errors")
    axis.set_title(f"Seeded errors caught against missed, {score['caught']} of "
                   f"{score['seeded_total']} overall")
    axis.legend(loc="upper right")
    figure.tight_layout()
    figure.savefig(PLOTS / "catch_rate.png", dpi=140)
    plt.close(figure)


def run_all():
    RESULTS.mkdir(exist_ok=True)
    PLOTS.mkdir(parents=True, exist_ok=True)

    every_exception, every_result = [], []
    last_variance = None
    for month in MONTHS:
        ctx, exceptions, results, variance = run_one(month)
        print_month_summary(month, ctx, exceptions, results, variance)
        every_exception.append(exceptions)
        every_result.append(results)
        if len(variance):
            last_variance = (variance, month)

    all_exceptions = pd.concat(every_exception, ignore_index=True)
    all_results = pd.concat(every_result, ignore_index=True)
    all_exceptions.to_csv(RESULTS / "exceptions_all.csv", index=False)
    all_results.to_csv(RESULTS / "controls_all.csv", index=False)

    score = score_against_key(all_exceptions)
    (RESULTS / "catch_rate.json").write_text(json.dumps(score, indent=2) + "\n")

    never_fired = sorted(set(all_results[all_results["exception_count"] == 0]["control_id"]) -
                         set(all_results[all_results["exception_count"] > 0]["control_id"]))
    summary = {
        "months": MONTHS,
        "controls_defined": len(controls.CONTROLS),
        "controls_that_never_fired": never_fired,
        "total_exceptions": int(len(all_exceptions)),
        "exceptions_by_severity": {k: int(v) for k, v in
                                   all_exceptions["severity"].value_counts().items()},
        "exceptions_by_control": {k: int(v) for k, v in
                                  all_exceptions["control_id"].value_counts().items()},
        "exposure_rows_read": int(sum(
            len(reconcile.load_month(m)["exposures"]) for m in MONTHS)),
        "normalisations_logged": int(sum(
            len(reconcile.load_month(m)["normalisations"]) for m in MONTHS)),
    }
    (RESULTS / "run_summary.json").write_text(json.dumps(summary, indent=2) + "\n")

    plot_exception_trend(all_results)
    plot_variance_waterfall(*last_variance)
    plot_catch_rate(score)

    print()
    print(f"caught {score['caught']} of {score['seeded_total']} seeded errors "
          f"({score['catch_rate']:.0%})")
    print(f"  {len(score['caught_only_by_movement_control'])} were caught only by the "
          f"movement threshold, which says look here and nothing more")
    print(f"  {len(score['caught_by_one_control_only'])} rest on a single control, so they "
          f"go undetected if that one control is removed or retuned")
    print(f"false positives: {score['false_positive_count']} entity-level exceptions with no "
          f"seeded error behind them, of which "
          f"{score['false_positives_after_a_seeded_error_on_the_same_entity']} land on an "
          f"entity that had a seeded error the month before")
    print(f"portfolio-level exceptions, scored separately: "
          f"{score['portfolio_level_exceptions']}")
    for kind in sorted(score["by_type"]):
        stats = score["by_type"][kind]
        print(f"  {kind:24s} {stats['caught']}/{stats['seeded']}")
    if score["missed_detail"]:
        print("missed:")
        for entry in score["missed_detail"]:
            print(f"  {entry['id']} {entry['month']} {entry['type']} {entry['entity_id']}")


def time_one_month(month):
    start = time.perf_counter()
    run_one(month)
    elapsed = time.perf_counter() - start
    timing = {
        "month": month,
        "seconds": round(elapsed, 3),
        "covers": ("load and normalise three extracts plus the prior month, run 18 controls, "
                   "decompose the variance, write the workbook, the commentary and the deck"),
        "machine": "not recorded, so this is a relative figure rather than a benchmark",
    }
    (RESULTS / "timing.json").write_text(json.dumps(timing, indent=2) + "\n")
    print(f"one month end to end: {elapsed:.2f} seconds, written to results/timing.json")
    return elapsed


if __name__ == "__main__":
    argument = sys.argv[1] if len(sys.argv) > 1 else "all"
    if argument == "all":
        run_all()
        time_one_month(MONTHS[-1])
    else:
        assert argument in MONTHS, f"{argument} is not one of {MONTHS}"
        ctx, exceptions, results, variance = run_one(argument)
        print_month_summary(argument, ctx, exceptions, results, variance)
