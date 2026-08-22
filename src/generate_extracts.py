"""Builds six months of counterparty exposure extracts and seeds 50 known errors.

The extracts are deliberately messy in ways that are ambient rather than counted:
header names drift, date formats change with whoever ran the export, and one
column gets abbreviated. Those are the backdrop. The 50 seeded errors listed in
data/seeded_errors.json are the things the control suite is scored against.
"""

import csv
import json
from datetime import date
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
EXTRACTS = ROOT / "data" / "extracts"
KEY_PATH = ROOT / "data" / "seeded_errors.json"

SEED = 4207
MONTHS = ["202601", "202602", "202603", "202604", "202605", "202606"]

MONTH_END = {
    "202601": date(2026, 1, 31),
    "202602": date(2026, 2, 28),
    "202603": date(2026, 3, 31),
    "202604": date(2026, 4, 30),
    "202605": date(2026, 5, 31),
    "202606": date(2026, 6, 30),
}
PRIOR_MONTH_END = {
    "202601": date(2025, 12, 31),
    "202602": date(2026, 1, 31),
    "202603": date(2026, 2, 28),
    "202604": date(2026, 3, 31),
    "202605": date(2026, 4, 30),
    "202606": date(2026, 5, 31),
}

ENTITIES = {
    "E001": ("Aditya Steelworks Ltd", ["TL", "WC", "LC", "OD"], "BBB", "INR"),
    "E002": ("Coastal Shipping Pvt Ltd", ["TL", "WC", "OD"], "BB", "USD"),
    "E003": ("Deccan Agro Exports", ["TL", "WC", "LC"], "BB", "INR"),
    "E004": ("Everest Textiles Ltd", ["TL", "WC"], "B", "INR"),
    "E005": ("Ganga Power Holdings", ["TL", "WC", "LC", "OD"], "A", "INR"),
    "E006": ("Harbour Logistics Ltd", ["TL", "WC", "LC"], "BBB", "USD"),
    "E007": ("Indus Cement Ltd", ["TL", "WC", "OD"], "BBB", "INR"),
    "E008": ("Kaveri Foods Pvt Ltd", ["TL", "WC", "LC"], "BB", "INR"),
    "E009": ("Meridian Pharma Ltd", ["TL", "WC", "LC", "OD"], "A", "INR"),
    "E010": ("Nilgiri Retail Ltd", ["TL", "WC", "OD"], "BB", "INR"),
    "E011": ("Orbit Telecom Ltd", ["TL", "WC", "LC"], "BBB", "INR"),
    "E012": ("Pinnacle Auto Components", ["TL", "WC", "LC", "OD"], "BBB", "INR"),
}

DETAIL_HEADER_STYLE = {
    "202601": ["entity_id", "entity_name", "facility_type", "currency",
               "exposure_amount", "as_of_date", "rating"],
    "202602": ["entity_id", "entity_name", "facility_type", "currency",
               "exposure_amount", "as_of_date", "rating"],
    "202603": ["Entity ID", "Entity Name", "Facility Type", "Currency",
               "Exposure Amount", "As Of Date", "Rating"],
    "202604": ["entity_id", "entity_name", "facility_type", "currency",
               "exposure_amt", "as_of_date", "rating"],
    "202605": ["EntityID", "EntityName", "FacilityType", "Currency",
               "ExposureAmount", "AsOfDate", "Rating"],
    "202606": [" entity_id", " entity_name", " facility_type", " currency",
               " exposure_amount", " as_of_date", " rating"],
}
CANONICAL_DETAIL = ["entity_id", "entity_name", "facility_type", "currency",
                    "exposure_amount", "as_of_date", "rating"]

SUMMARY_HEADER_STYLE = {m: ["entity_id", "entity_name", "total_exposure", "as_of_date"]
                        for m in MONTHS}
SUMMARY_HEADER_STYLE["202603"] = ["Entity ID", "Entity Name", "Total Exposure", "As Of Date"]
CANONICAL_SUMMARY = ["entity_id", "entity_name", "total_exposure", "as_of_date"]

# The export is run by hand and the operator's locale decides the date format,
# which is why this varies by month rather than by file.
DATE_FORMAT = {
    "202601": "%Y-%m-%d",
    "202602": "%d/%m/%Y",
    "202603": "%d-%b-%Y",
    "202604": "%Y-%m-%d",
    "202605": "%m/%d/%Y",
    "202606": "%d.%m.%Y",
}

# Real business movements, not errors. They should raise a movement exception and
# then be explained in the commentary rather than corrected.
GENUINE_MOVEMENTS = {("202602", "E010"): 0.72, ("202604", "E007"): 1.35}

INJECTIONS = [
    ("duplicate_row", "202601", "E002", "WC"),
    ("duplicate_row", "202602", "E007", "TL"),
    ("duplicate_row", "202603", "E001", "LC"),
    ("duplicate_row", "202604", "E010", "OD"),
    ("duplicate_row", "202605", "E004", "TL"),
    ("duplicate_row", "202606", "E011", "WC"),
    ("duplicate_row", "202606", "E003", "TL"),

    ("wrong_year_date", "202602", "E005", None),
    ("wrong_year_date", "202603", "E008", None),
    ("wrong_year_date", "202603", "E012", None),
    ("wrong_year_date", "202604", "E002", None),
    ("wrong_year_date", "202605", "E009", None),
    ("wrong_year_date", "202606", "E006", None),

    ("number_as_text", "202601", "E006", "TL"),
    ("number_as_text", "202601", "E009", "WC"),
    ("number_as_text", "202602", "E003", "LC"),
    ("number_as_text", "202603", "E010", "TL"),
    ("number_as_text", "202604", "E005", "WC"),
    ("number_as_text", "202604", "E012", "TL"),
    ("number_as_text", "202605", "E001", "OD"),
    ("number_as_text", "202606", "E008", "WC"),

    ("missing_entity", "202602", "E011", None),
    ("missing_entity", "202603", "E004", None),
    ("missing_entity", "202605", "E007", None),
    ("missing_entity", "202606", "E002", None),

    ("sign_flip", "202601", "E012", "TL"),
    ("sign_flip", "202602", "E009", "LC"),
    ("sign_flip", "202603", "E006", "WC"),
    ("sign_flip", "202604", "E008", "TL"),
    ("sign_flip", "202605", "E010", "WC"),

    ("detail_summary_break", "202601", "E003", None),
    ("detail_summary_break", "202602", "E001", None),
    ("detail_summary_break", "202603", "E005", None),
    ("detail_summary_break", "202604", "E009", None),
    ("detail_summary_break", "202605", "E012", None),
    ("detail_summary_break", "202606", "E010", None),

    ("whitespace_key", "202601", "E005", "WC"),
    ("whitespace_key", "202602", "E010", "TL"),
    ("whitespace_key", "202603", "E002", "OD"),
    ("whitespace_key", "202604", "E001", "TL"),
    ("whitespace_key", "202604", "E006", "LC"),
    ("whitespace_key", "202605", "E003", "WC"),
    ("whitespace_key", "202606", "E009", "TL"),

    ("unmapped_entity", "202601", "E091", None),
    ("unmapped_entity", "202602", "E092", None),
    ("unmapped_entity", "202604", "E093", None),
    ("unmapped_entity", "202606", "E094", None),

    ("stale_asof_date", "202602", "E004", None),
    ("stale_asof_date", "202604", "E011", None),
    ("stale_asof_date", "202605", "E005", None),
]


def build_clean_months(rng):
    base = {}
    for entity_id, (_, facilities, _, _) in ENTITIES.items():
        for facility in facilities:
            base[(entity_id, facility)] = round(float(rng.uniform(2.0e7, 9.0e8)), 2)

    detail = {}
    running = dict(base)
    for month in MONTHS:
        rows = []
        for entity_id, (name, facilities, rating, currency) in ENTITIES.items():
            shock = GENUINE_MOVEMENTS.get((month, entity_id), 1.0)
            for facility in facilities:
                drift = float(rng.normal(1.0, 0.03))
                running[(entity_id, facility)] = round(
                    running[(entity_id, facility)] * drift * shock, 2)
                rows.append({
                    "entity_id": entity_id,
                    "entity_name": name,
                    "facility_type": facility,
                    "currency": currency,
                    "exposure_amount": running[(entity_id, facility)],
                    "as_of_date": MONTH_END[month],
                    "rating": rating,
                })
        detail[month] = rows
    return detail


def summarise(detail):
    summary = {}
    for month, rows in detail.items():
        totals = {}
        for row in rows:
            totals.setdefault(row["entity_id"], [row["entity_name"], 0.0])
            totals[row["entity_id"]][1] += row["exposure_amount"]
        summary[month] = [
            {"entity_id": entity_id, "entity_name": name,
             "total_exposure": round(total, 2), "as_of_date": MONTH_END[month]}
            for entity_id, (name, total) in totals.items()
        ]
    return summary


def find_row(rows, entity_id, facility):
    for row in rows:
        if row["entity_id"] == entity_id and row["facility_type"] == facility:
            return row
    raise KeyError(f"no row for {entity_id}/{facility}")


def inject(detail, summary, rng):
    key = []
    for index, (kind, month, entity_id, facility) in enumerate(INJECTIONS, start=1):
        error_id = f"ERR-{index:03d}"
        rows = detail[month]

        if kind == "duplicate_row":
            row = find_row(rows, entity_id, facility)
            rows.append(dict(row))
            description = (f"{entity_id} {facility} facility row written twice in the "
                           f"{month} exposure extract")

        elif kind == "wrong_year_date":
            correct = MONTH_END[month]
            wrong = date(correct.year - 1, correct.month, correct.day)
            for row in rows:
                if row["entity_id"] == entity_id:
                    row["as_of_date"] = wrong
            description = (f"{entity_id} rows carry as-of date {wrong.isoformat()} "
                           f"instead of {correct.isoformat()}")

        elif kind == "number_as_text":
            row = find_row(rows, entity_id, facility)
            row["exposure_amount"] = f"{row['exposure_amount']:,.2f}"
            description = (f"{entity_id} {facility} exposure written as text with "
                           f"thousands separators: {row['exposure_amount']}")

        elif kind == "missing_entity":
            detail[month] = [r for r in rows if r["entity_id"] != entity_id]
            summary[month] = [r for r in summary[month] if r["entity_id"] != entity_id]
            description = (f"{entity_id} present in the prior month but absent from the "
                           f"{month} extract entirely")

        elif kind == "sign_flip":
            row = find_row(rows, entity_id, facility)
            row["exposure_amount"] = -row["exposure_amount"]
            description = (f"{entity_id} {facility} exposure carries a negative sign "
                           f"on a drawn facility")

        elif kind == "detail_summary_break":
            delta = 1.0 + float(rng.uniform(0.03, 0.08))
            for row in summary[month]:
                if row["entity_id"] == entity_id:
                    row["total_exposure"] = round(row["total_exposure"] * delta, 2)
            description = (f"{entity_id} summary total overstated against the detail "
                           f"in {month}")

        elif kind == "whitespace_key":
            row = find_row(rows, entity_id, facility)
            row["entity_id"] = entity_id + " "
            description = (f"{entity_id} {facility} row carries a trailing space on the "
                           f"entity key")

        elif kind == "unmapped_entity":
            name, _, _, _ = ENTITIES["E001"]
            amount = round(float(rng.uniform(1.0e7, 6.0e7)), 2)
            rows.append({
                "entity_id": entity_id,
                "entity_name": f"Unknown Counterparty {entity_id}",
                "facility_type": "WC",
                "currency": "INR",
                "exposure_amount": amount,
                "as_of_date": MONTH_END[month],
                "rating": "NR",
            })
            summary[month].append({
                "entity_id": entity_id,
                "entity_name": f"Unknown Counterparty {entity_id}",
                "total_exposure": amount,
                "as_of_date": MONTH_END[month],
            })
            description = (f"{entity_id} appears in the {month} exposure extract with "
                           f"no matching limit record")

        elif kind == "stale_asof_date":
            stale = PRIOR_MONTH_END[month]
            for row in rows:
                if row["entity_id"] == entity_id:
                    row["as_of_date"] = stale
            description = (f"{entity_id} rows carry the prior month end "
                           f"{stale.isoformat()} in the {month} extract")

        else:
            raise ValueError(f"unknown injection type {kind}")

        key.append({"id": error_id, "month": month, "type": kind,
                    "entity_id": entity_id, "facility_type": facility,
                    "description": description})
    return key


def set_limits(clean_summary):
    """Headroom of 30% over the opening month, so ordinary drift stays inside the limit."""
    return {row["entity_id"]: round(row["total_exposure"] * 1.30, -6)
            for row in clean_summary[MONTHS[0]]}


def write_month(month, detail_rows, summary_rows, limits):
    fmt = DATE_FORMAT[month]

    detail_out = EXTRACTS / f"exposures_{month}.csv"
    with detail_out.open("w", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(DETAIL_HEADER_STYLE[month])
        for row in detail_rows:
            amount = row["exposure_amount"]
            amount_text = amount if isinstance(amount, str) else f"{amount:.2f}"
            writer.writerow([row["entity_id"], row["entity_name"], row["facility_type"],
                             row["currency"], amount_text,
                             row["as_of_date"].strftime(fmt), row["rating"]])

    summary_out = EXTRACTS / f"summary_{month}.csv"
    with summary_out.open("w", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(SUMMARY_HEADER_STYLE[month])
        for row in summary_rows:
            writer.writerow([row["entity_id"], row["entity_name"],
                             f"{row['total_exposure']:.2f}",
                             row["as_of_date"].strftime(fmt)])

    limits_out = EXTRACTS / f"limits_{month}.csv"
    with limits_out.open("w", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(["entity_id", "limit_amount", "limit_type", "review_date"])
        for entity_id in ENTITIES:
            writer.writerow([entity_id, f"{limits[entity_id]:.2f}", "aggregate",
                             MONTH_END[month].strftime(fmt)])


def read_raw(path):
    with path.open(newline="") as handle:
        reader = csv.reader(handle)
        header = [h.strip().lower().replace(" ", "_") for h in next(reader)]
        header = ["exposure_amount" if h in ("exposure_amt", "exposureamount") else h
                  for h in header]
        header = [{"entityid": "entity_id", "entityname": "entity_name",
                   "facilitytype": "facility_type", "asofdate": "as_of_date",
                   "totalexposure": "total_exposure"}.get(h, h) for h in header]
        return [dict(zip(header, row)) for row in reader]


def verify(key):
    """Re-reads what was written and confirms every seeded error is really there."""
    assert len(key) == 50, f"answer key holds {len(key)} entries, expected 50"
    ids = [entry["id"] for entry in key]
    assert len(set(ids)) == 50, "answer key has duplicate ids"

    detail = {m: read_raw(EXTRACTS / f"exposures_{m}.csv") for m in MONTHS}
    summary = {m: read_raw(EXTRACTS / f"summary_{m}.csv") for m in MONTHS}
    limits = {m: read_raw(EXTRACTS / f"limits_{m}.csv") for m in MONTHS}

    def parsed(month, text):
        from datetime import datetime
        return datetime.strptime(text, DATE_FORMAT[month]).date()

    def numeric(text):
        return float(text.replace(",", ""))

    for entry in key:
        month, kind, entity_id = entry["month"], entry["type"], entry["entity_id"]
        rows = detail[month]
        mine = [r for r in rows if r["entity_id"].strip() == entity_id]

        if kind == "duplicate_row":
            matches = [r for r in mine if r["facility_type"] == entry["facility_type"]]
            assert len(matches) == 2, f"{entry['id']}: expected 2 rows, saw {len(matches)}"
        elif kind == "wrong_year_date":
            years = {parsed(month, r["as_of_date"]).year for r in mine}
            assert years == {MONTH_END[month].year - 1}, f"{entry['id']}: years {years}"
        elif kind == "number_as_text":
            matches = [r for r in mine if r["facility_type"] == entry["facility_type"]]
            assert any("," in r["exposure_amount"] for r in matches), f"{entry['id']}: no separator"
        elif kind == "missing_entity":
            assert not mine, f"{entry['id']}: {entity_id} still present in {month}"
            prior = MONTHS[MONTHS.index(month) - 1]
            assert any(r["entity_id"].strip() == entity_id for r in detail[prior]), \
                f"{entry['id']}: {entity_id} was not in {prior} either"
        elif kind == "sign_flip":
            matches = [r for r in mine if r["facility_type"] == entry["facility_type"]]
            assert any(numeric(r["exposure_amount"]) < 0 for r in matches), f"{entry['id']}: not negative"
        elif kind == "detail_summary_break":
            detail_total = sum(numeric(r["exposure_amount"]) for r in mine)
            stated = [numeric(r["total_exposure"]) for r in summary[month]
                      if r["entity_id"].strip() == entity_id]
            assert stated and abs(stated[0] - detail_total) > 1.0, \
                f"{entry['id']}: summary ties to detail"
        elif kind == "whitespace_key":
            matches = [r for r in rows if r["entity_id"] != r["entity_id"].strip()
                       and r["entity_id"].strip() == entity_id]
            assert matches, f"{entry['id']}: no untrimmed key found"
        elif kind == "unmapped_entity":
            assert mine, f"{entry['id']}: {entity_id} not in detail"
            assert not any(r["entity_id"].strip() == entity_id for r in limits[month]), \
                f"{entry['id']}: {entity_id} has a limit record"
        elif kind == "stale_asof_date":
            dates = {parsed(month, r["as_of_date"]) for r in mine}
            assert dates == {PRIOR_MONTH_END[month]}, f"{entry['id']}: dates {dates}"
        else:
            raise ValueError(kind)

    print(f"verified all {len(key)} seeded errors are present in the written files")


def main():
    EXTRACTS.mkdir(parents=True, exist_ok=True)
    for old in EXTRACTS.glob("*.csv"):
        old.unlink()

    rng = np.random.default_rng(SEED)
    detail = build_clean_months(rng)
    summary = summarise(detail)
    limits = set_limits(summary)
    key = inject(detail, summary, rng)

    for month in MONTHS:
        write_month(month, detail[month], summary[month], limits)

    KEY_PATH.write_text(json.dumps(key, indent=2) + "\n")

    counts = {}
    for entry in key:
        counts[entry["type"]] = counts.get(entry["type"], 0) + 1
    print(f"wrote {len(list(EXTRACTS.glob('*.csv')))} extract files to {EXTRACTS}")
    print(f"seeded {len(key)} errors across {len(MONTHS)} months")
    for kind in sorted(counts):
        print(f"  {kind:24s} {counts[kind]}")

    verify(key)


if __name__ == "__main__":
    main()
