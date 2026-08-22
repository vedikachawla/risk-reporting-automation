"""Loads a month of extracts, normalises them, and ties detail to summary.

Nothing is cleaned quietly. Every rename, strip and coercion writes a row into the
normalisation log with the record it touched, so a cleaning step and a bug can be told
apart when the numbers move.
"""

import re
from datetime import date
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
EXTRACTS = ROOT / "data" / "extracts"

MONTHS = ["202601", "202602", "202603", "202604", "202605", "202606"]

MONTH_END = {
    "202601": date(2026, 1, 31),
    "202602": date(2026, 2, 28),
    "202603": date(2026, 3, 31),
    "202604": date(2026, 4, 30),
    "202605": date(2026, 5, 31),
    "202606": date(2026, 6, 30),
}

# Hardcoded because the file itself cannot tell you which of 03/04/2026 it means.
# In production this comes from the source system contract, not from inspection.
DATE_FORMAT = {
    "202601": "%Y-%m-%d",
    "202602": "%d/%m/%Y",
    "202603": "%d-%b-%Y",
    "202604": "%Y-%m-%d",
    "202605": "%m/%d/%Y",
    "202606": "%d.%m.%Y",
}

# exposure_amt is the one that cannot be derived from a rule. It has to be listed.
COLUMN_ALIASES = {
    "entityid": "entity_id",
    "entity_id": "entity_id",
    "entityname": "entity_name",
    "entity_name": "entity_name",
    "facilitytype": "facility_type",
    "facility_type": "facility_type",
    "currency": "currency",
    "exposureamount": "exposure_amount",
    "exposure_amount": "exposure_amount",
    "exposure_amt": "exposure_amount",
    "asofdate": "as_of_date",
    "as_of_date": "as_of_date",
    "rating": "rating",
    "totalexposure": "total_exposure",
    "total_exposure": "total_exposure",
    "limit_amount": "limit_amount",
    "limit_type": "limit_type",
    "review_date": "review_date",
}

EXPOSURE_COLUMNS = ["entity_id", "entity_name", "facility_type", "currency",
                    "exposure_amount", "as_of_date", "rating"]
SUMMARY_COLUMNS = ["entity_id", "entity_name", "total_exposure", "as_of_date"]
LIMIT_COLUMNS = ["entity_id", "limit_amount", "limit_type", "review_date"]

CLEAN_NUMBER = re.compile(r"^-?\d+(\.\d+)?$")

TIE_TOLERANCE = 1.00
PORTFOLIO_TIE_TOLERANCE = 100.00
MOVEMENT_PCT = 0.15
MOVEMENT_ABS = 50_000_000.0


def normalise_headers(frame, source, log):
    renamed = {}
    for column in frame.columns:
        flat = column.strip().lower().replace(" ", "_")
        canonical = COLUMN_ALIASES.get(flat, flat)
        if canonical != column:
            log.append({"source": source, "step": "rename_column", "record": column,
                        "before": column, "after": canonical})
        renamed[column] = canonical
    return frame.rename(columns=renamed)


def strip_keys(frame, source, log):
    stripped = frame["entity_id"].str.strip().str.upper()
    changed = frame.index[stripped != frame["entity_id"]]
    for i in changed:
        log.append({"source": source, "step": "strip_entity_key", "record": f"row {i}",
                    "before": repr(frame.at[i, "entity_id"]), "after": stripped.at[i]})
    frame = frame.copy()
    frame["entity_id_raw"] = frame["entity_id"]
    frame["entity_id"] = stripped
    return frame


def coerce_amount(frame, column, source, log):
    raw = frame[column].str.strip()
    dirty = frame.index[~raw.str.match(CLEAN_NUMBER)]
    for i in dirty:
        log.append({"source": source, "step": "coerce_amount", "record": f"row {i}",
                    "before": repr(frame.at[i, column]),
                    "after": raw.at[i].replace(",", "").replace(" ", "")})
    frame = frame.copy()
    frame[f"{column}_raw"] = frame[column]
    frame[column] = pd.to_numeric(raw.str.replace(",", "", regex=False), errors="coerce")
    return frame


def parse_dates(frame, column, month, source, log):
    fmt = DATE_FORMAT[month]
    parsed = pd.to_datetime(frame[column].str.strip(), format=fmt, errors="coerce")
    log.append({"source": source, "step": "parse_date", "record": column,
                "before": fmt, "after": f"{int(parsed.notna().sum())}/{len(frame)} parsed"})
    frame = frame.copy()
    frame[f"{column}_raw"] = frame[column]
    frame[column] = parsed
    return frame


def load_month(month):
    log = []
    files = {"exposures": EXPOSURE_COLUMNS, "summary": SUMMARY_COLUMNS, "limits": LIMIT_COLUMNS}
    frames = {}

    for name, expected in files.items():
        path = EXTRACTS / f"{name}_{month}.csv"
        frame = pd.read_csv(path, dtype=str, keep_default_na=False)
        rows_in = len(frame)
        frame = normalise_headers(frame, path.name, log)
        frame = strip_keys(frame, path.name, log)

        amount_column = {"exposures": "exposure_amount", "summary": "total_exposure",
                         "limits": "limit_amount"}[name]
        if amount_column in frame.columns:
            frame = coerce_amount(frame, amount_column, path.name, log)

        date_column = "review_date" if name == "limits" else "as_of_date"
        if date_column in frame.columns:
            frame = parse_dates(frame, date_column, month, path.name, log)

        assert len(frame) == rows_in, f"{path.name}: normalisation changed row count"
        missing = [c for c in expected if c not in frame.columns]
        frame.attrs["missing_columns"] = missing
        frame.attrs["source_file"] = path.name
        frames[name] = frame

    frames["month"] = month
    frames["normalisations"] = pd.DataFrame(log, columns=["source", "step", "record",
                                                          "before", "after"])
    return frames


def tie_out(exposures, summary):
    detail = (exposures.groupby("entity_id", as_index=False)["exposure_amount"]
              .sum().rename(columns={"exposure_amount": "detail_total"}))
    stated = (summary.groupby("entity_id", as_index=False)["total_exposure"]
              .sum().rename(columns={"total_exposure": "summary_total"}))

    tied = detail.merge(stated, on="entity_id", how="outer")
    assert tied.entity_id.is_unique, "tie-out produced a repeated entity"
    assert len(tied) >= max(len(detail), len(stated)), "outer join lost rows"

    tied["detail_total"] = tied["detail_total"].fillna(0.0)
    tied["summary_total"] = tied["summary_total"].fillna(0.0)
    tied["difference"] = tied["detail_total"] - tied["summary_total"]
    tied["ties"] = tied["difference"].abs() <= TIE_TOLERANCE
    return tied.sort_values("entity_id").reset_index(drop=True)


def movements(current_tie, prior_tie):
    """Entity-level movement on the detail side, since that is the side we rebuild."""
    current = current_tie[["entity_id", "detail_total"]].rename(
        columns={"detail_total": "current_total"})
    prior = prior_tie[["entity_id", "detail_total"]].rename(
        columns={"detail_total": "prior_total"})

    moved = current.merge(prior, on="entity_id", how="outer")
    assert moved.entity_id.is_unique, "movement join produced a repeated entity"

    moved["current_total"] = moved["current_total"].fillna(0.0)
    moved["prior_total"] = moved["prior_total"].fillna(0.0)
    moved["change"] = moved["current_total"] - moved["prior_total"]
    moved["pct_change"] = moved.apply(
        lambda r: r["change"] / r["prior_total"] if r["prior_total"] else float("nan"), axis=1)
    moved["breach"] = (moved["pct_change"].abs() > MOVEMENT_PCT) & \
                      (moved["change"].abs() > MOVEMENT_ABS)
    return moved.sort_values("entity_id").reset_index(drop=True)


def decompose_movement(current_exposures, prior_exposures):
    """Splits each entity's month-on-month change into like-for-like, added and removed.

    The three parts have to add back to the total change. If they do not, the facility
    keys did not line up and the split is meaningless, so it is asserted rather than
    trusted.
    """
    def facility_totals(frame):
        return (frame.groupby(["entity_id", "facility_type"], as_index=False)["exposure_amount"]
                .sum())

    current = facility_totals(current_exposures).rename(columns={"exposure_amount": "current"})
    prior = facility_totals(prior_exposures).rename(columns={"exposure_amount": "prior"})

    joined = current.merge(prior, on=["entity_id", "facility_type"], how="outer")
    assert not joined.duplicated(["entity_id", "facility_type"]).any(), \
        "facility key repeated after the movement join"

    both = joined["current"].notna() & joined["prior"].notna()
    joined["like_for_like"] = 0.0
    joined.loc[both, "like_for_like"] = joined.loc[both, "current"] - joined.loc[both, "prior"]
    joined["added"] = joined["current"].where(joined["prior"].isna(), 0.0).fillna(0.0)
    joined["removed"] = -joined["prior"].where(joined["current"].isna(), 0.0).fillna(0.0)

    parts = (joined.groupby("entity_id", as_index=False)[["like_for_like", "added", "removed"]]
             .sum())
    totals = (joined.fillna({"current": 0.0, "prior": 0.0})
              .groupby("entity_id", as_index=False)[["current", "prior"]].sum())

    variance = parts.merge(totals, on="entity_id", how="outer")
    variance["change"] = variance["current"] - variance["prior"]
    rebuilt = variance["like_for_like"] + variance["added"] + variance["removed"]
    assert (rebuilt - variance["change"]).abs().max() < 0.01, \
        "movement parts do not add back to the total change"

    variance["pct_change"] = variance.apply(
        lambda r: r["change"] / r["prior"] if r["prior"] else float("nan"), axis=1)
    variance["breach"] = (variance["pct_change"].abs() > MOVEMENT_PCT) & \
                         (variance["change"].abs() > MOVEMENT_ABS)
    return variance.sort_values("entity_id").reset_index(drop=True)


def attach_root_cause(variance, exceptions):
    """Root cause comes from the exception log, not from reading the numbers."""
    causes = []
    for row in variance.itertuples():
        if not row.breach:
            causes.append("")
            continue
        hits = exceptions[(exceptions["entity_id"] == row.entity_id) &
                          (exceptions["control_id"] != "CTL-17")]
        if len(hits):
            causes.append("flagged by " + ", ".join(sorted(set(hits["control_id"]))))
        else:
            causes.append("no other control fired, needs written commentary")
    variance = variance.copy()
    variance["root_cause"] = causes
    return variance


def entity_population(current_ids, prior_ids):
    current, prior = set(current_ids), set(prior_ids)
    return sorted(prior - current), sorted(current - prior)


def prior_month(month):
    i = MONTHS.index(month)
    return MONTHS[i - 1] if i > 0 else None


if __name__ == "__main__":
    for m in MONTHS:
        data = load_month(m)
        tied = tie_out(data["exposures"], data["summary"])
        breaks = tied[~tied["ties"]]
        print(f"{m}: {len(data['exposures'])} exposure rows, "
              f"{len(data['normalisations'])} normalisations logged, "
              f"{len(breaks)} entities where detail does not tie to summary")
        for _, row in breaks.iterrows():
            print(f"    {row.entity_id} detail {row.detail_total:,.2f} "
                  f"summary {row.summary_total:,.2f} diff {row.difference:,.2f}")
