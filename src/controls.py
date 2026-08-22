"""The catalogue in docs/control-catalogue.md, implemented.

One function per control, named after the control. Each returns a list of exception rows
and an empty list means the control passed. The exception rows are the deliverable. The
pass flag on its own tells a reviewer nothing they can act on.
"""

from pathlib import Path

import pandas as pd

import reconcile
from reconcile import MONTH_END, MONTHS

RATING_SCALE = {"AAA", "AA", "A", "BBB", "BB", "B", "CCC", "CC", "C", "D", "NR"}
CURRENCIES = {"INR", "USD"}
MAX_FACILITY = 2_000_000_000.0
MIN_FACILITY = 1_000.0
UTILISATION_LIMIT = 1.00

PORTFOLIO = "PORTFOLIO"


def exception(control_id, entity_id, period, observed, expected, severity):
    return {"control_id": control_id, "entity_id": entity_id, "period": period,
            "observed_value": observed, "expected_value": expected, "severity": severity}


def ctl_01_header_shape(ctx):
    rows = []
    for name in ("exposures", "summary", "limits"):
        for column in ctx[name].attrs["missing_columns"]:
            rows.append(exception("CTL-01", PORTFOLIO, ctx["month"],
                                  f"{ctx[name].attrs['source_file']} has no {column}",
                                  column, "high"))
    return rows


def ctl_02_entity_key_hygiene(ctx):
    frame = ctx["exposures"]
    dirty = frame[frame["entity_id_raw"] != frame["entity_id"]]
    return [exception("CTL-02", r.entity_id, ctx["month"], repr(r.entity_id_raw),
                      r.entity_id, "high") for r in dirty.itertuples()]


def ctl_03_numeric_type_integrity(ctx):
    frame = ctx["exposures"]
    raw = frame["exposure_amount_raw"].str.strip()
    dirty = frame[~raw.str.match(reconcile.CLEAN_NUMBER)]
    return [exception("CTL-03", r.entity_id, ctx["month"], repr(r.exposure_amount_raw),
                      "numeric with no separators", "high") for r in dirty.itertuples()]


def ctl_04_duplicate_facility_rows(ctx):
    counts = ctx["exposures"].groupby(["entity_id", "facility_type"]).size()
    return [exception("CTL-04", entity, ctx["month"], f"{n} rows for {facility}", "1 row", "high")
            for (entity, facility), n in counts.items() if n > 1]


def ctl_05_asof_date_matches_period(ctx):
    expected = pd.Timestamp(MONTH_END[ctx["month"]])
    frame = ctx["exposures"]
    wrong = frame[frame["as_of_date"].notna() & (frame["as_of_date"] != expected)]
    seen = {}
    for r in wrong.itertuples():
        seen.setdefault(r.entity_id, r.as_of_date)
    return [exception("CTL-05", entity, ctx["month"], value.date().isoformat(),
                      expected.date().isoformat(), "high") for entity, value in seen.items()]


def ctl_06_date_parse_coverage(ctx):
    frame = ctx["exposures"]
    unparsed = frame[frame["as_of_date"].isna()]
    return [exception("CTL-06", r.entity_id, ctx["month"], repr(r.as_of_date_raw),
                      f"parses under {reconcile.DATE_FORMAT[ctx['month']]}", "high")
            for r in unparsed.itertuples()]


def ctl_07_mandatory_fields(ctx):
    frame = ctx["exposures"]
    rows = []
    for column in ("entity_id_raw", "facility_type", "currency", "exposure_amount_raw"):
        blank = frame[frame[column].str.strip() == ""]
        rows.extend(exception("CTL-07", r.entity_id, ctx["month"], f"{column} is blank",
                              "populated", "medium") for r in blank.itertuples())
    return rows


def ctl_08_sign_convention(ctx):
    frame = ctx["exposures"]
    negative = frame[frame["exposure_amount"] < 0]
    return [exception("CTL-08", r.entity_id, ctx["month"], f"{r.exposure_amount:,.2f}",
                      "at or above zero", "high") for r in negative.itertuples()]


def ctl_09_amount_magnitude(ctx):
    frame = ctx["exposures"]
    size = frame["exposure_amount"].abs()
    odd = frame[(size > MAX_FACILITY) | (size < MIN_FACILITY)]
    return [exception("CTL-09", r.entity_id, ctx["month"], f"{r.exposure_amount:,.2f}",
                      f"between {MIN_FACILITY:,.0f} and {MAX_FACILITY:,.0f}", "medium")
            for r in odd.itertuples()]


def ctl_10_rating_domain(ctx):
    frame = ctx["exposures"]
    off = frame[~frame["rating"].str.strip().str.upper().isin(RATING_SCALE)]
    return [exception("CTL-10", r.entity_id, ctx["month"], r.rating, "on the rating scale", "low")
            for r in off.itertuples()]


def ctl_11_currency_domain(ctx):
    frame = ctx["exposures"]
    off = frame[~frame["currency"].str.strip().str.upper().isin(CURRENCIES)]
    return [exception("CTL-11", r.entity_id, ctx["month"], r.currency,
                      " or ".join(sorted(CURRENCIES)), "medium") for r in off.itertuples()]


def ctl_12_detail_ties_to_summary(ctx):
    breaks = ctx["tie"][~ctx["tie"]["ties"]]
    return [exception("CTL-12", r.entity_id, ctx["month"], f"detail {r.detail_total:,.2f}",
                      f"summary {r.summary_total:,.2f}", "high") for r in breaks.itertuples()]


def ctl_13_portfolio_ties(ctx):
    detail = ctx["tie"]["detail_total"].sum()
    stated = ctx["tie"]["summary_total"].sum()
    if abs(detail - stated) <= reconcile.PORTFOLIO_TIE_TOLERANCE:
        return []
    return [exception("CTL-13", PORTFOLIO, ctx["month"], f"detail {detail:,.2f}",
                      f"summary {stated:,.2f}", "high")]


def ctl_14_entity_population(ctx):
    if ctx["prior_entities"] is None:
        return []
    missing, _ = reconcile.entity_population(ctx["exposures"]["entity_id"], ctx["prior_entities"])
    return [exception("CTL-14", entity, ctx["month"], "absent this month",
                      "present, as last month", "high") for entity in missing]


def ctl_15_new_entity(ctx):
    if ctx["prior_entities"] is None:
        return []
    _, new = reconcile.entity_population(ctx["exposures"]["entity_id"], ctx["prior_entities"])
    return [exception("CTL-15", entity, ctx["month"], "not present last month",
                      "a prior month record", "medium") for entity in new]


def ctl_16_reference_data_complete(ctx):
    known = set(ctx["limits"]["entity_id"])
    unmapped = sorted(set(ctx["exposures"]["entity_id"]) - known)
    return [exception("CTL-16", entity, ctx["month"], "no limit record", "a limit record", "high")
            for entity in unmapped]


def ctl_17_period_movement(ctx):
    if ctx["movement"] is None:
        return []
    breaches = ctx["movement"][ctx["movement"]["breach"]]
    return [exception("CTL-17", r.entity_id, ctx["month"],
                      f"{r.change:,.2f} ({r.pct_change:+.1%})",
                      f"within {reconcile.MOVEMENT_PCT:.0%}", "medium")
            for r in breaches.itertuples()]


def ctl_18_limit_utilisation(ctx):
    limits = ctx["limits"].set_index("entity_id")["limit_amount"]
    rows = []
    for r in ctx["tie"].itertuples():
        if r.entity_id not in limits.index:
            continue
        used = r.detail_total / limits[r.entity_id]
        if used > UTILISATION_LIMIT:
            rows.append(exception("CTL-18", r.entity_id, ctx["month"], f"{used:.1%} of limit",
                                  "at or under 100%", "high"))
    return rows


CONTROLS = [
    ("CTL-01", "Header shape", ctl_01_header_shape),
    ("CTL-02", "Entity key hygiene", ctl_02_entity_key_hygiene),
    ("CTL-03", "Numeric type integrity", ctl_03_numeric_type_integrity),
    ("CTL-04", "Duplicate facility rows", ctl_04_duplicate_facility_rows),
    ("CTL-05", "As-of date agrees with period", ctl_05_asof_date_matches_period),
    ("CTL-06", "Date parse coverage", ctl_06_date_parse_coverage),
    ("CTL-07", "Mandatory field completeness", ctl_07_mandatory_fields),
    ("CTL-08", "Sign convention on drawn exposure", ctl_08_sign_convention),
    ("CTL-09", "Amount magnitude bounds", ctl_09_amount_magnitude),
    ("CTL-10", "Rating domain", ctl_10_rating_domain),
    ("CTL-11", "Currency domain", ctl_11_currency_domain),
    ("CTL-12", "Detail ties to summary by entity", ctl_12_detail_ties_to_summary),
    ("CTL-13", "Detail ties to summary at portfolio level", ctl_13_portfolio_ties),
    ("CTL-14", "Entity population against prior month", ctl_14_entity_population),
    ("CTL-15", "New entity without a prior-month record", ctl_15_new_entity),
    ("CTL-16", "Reference data completeness", ctl_16_reference_data_complete),
    ("CTL-17", "Period-over-period movement", ctl_17_period_movement),
    ("CTL-18", "Limit utilisation", ctl_18_limit_utilisation),
]

CONTROL_NAMES = {cid: name for cid, name, _ in CONTROLS}


def build_context(month):
    data = reconcile.load_month(month)
    tie = reconcile.tie_out(data["exposures"], data["summary"])

    previous = reconcile.prior_month(month)
    if previous is None:
        prior_entities, movement = None, None
    else:
        prior_data = reconcile.load_month(previous)
        prior_tie = reconcile.tie_out(prior_data["exposures"], prior_data["summary"])
        prior_entities = sorted(set(prior_data["exposures"]["entity_id"]))
        movement = reconcile.movements(tie, prior_tie)

    return {"month": month, "exposures": data["exposures"], "summary": data["summary"],
            "limits": data["limits"], "normalisations": data["normalisations"],
            "tie": tie, "prior_entities": prior_entities, "movement": movement}


def run_controls(ctx):
    exceptions, results = [], []
    for control_id, name, func in CONTROLS:
        raised = func(ctx)
        for row in raised:
            row["control_name"] = name
        exceptions.extend(raised)
        results.append({"control_id": control_id, "control_name": name,
                        "period": ctx["month"], "passed": not raised,
                        "exception_count": len(raised)})

    columns = ["control_id", "control_name", "entity_id", "period", "observed_value",
               "expected_value", "severity"]
    return pd.DataFrame(exceptions, columns=columns), pd.DataFrame(results)


if __name__ == "__main__":
    for m in MONTHS:
        exceptions, results = run_controls(build_context(m))
        failed = results[~results["passed"]]
        print(f"{m}: {len(exceptions)} exceptions from {len(failed)} of {len(results)} controls")
        for _, row in failed.iterrows():
            print(f"    {row.control_id} {row.control_name:42s} {row.exception_count}")
