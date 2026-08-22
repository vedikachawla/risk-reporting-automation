"""Tests the control logic on small frames built here, not on the generated extracts.

A control tested against the generated data only tells you the generator and the control
agree with each other. These build the input by hand so the expected answer is obvious
from reading the test.
"""

import sys
from pathlib import Path

import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

import controls
import reconcile


def exposure_frame(rows):
    frame = pd.DataFrame(rows, columns=["entity_id", "entity_name", "facility_type",
                                        "currency", "exposure_amount", "as_of_date",
                                        "rating"])
    frame["entity_id_raw"] = frame["entity_id"]
    frame["exposure_amount_raw"] = frame["exposure_amount"].map(lambda v: f"{v:.2f}")
    frame["as_of_date"] = pd.to_datetime(frame["as_of_date"])
    frame["as_of_date_raw"] = frame["as_of_date"].dt.strftime("%Y-%m-%d")
    return frame


def context(exposures, month="202601", **overrides):
    ctx = {"month": month, "exposures": exposures, "prior_entities": None, "movement": None,
           "limits": pd.DataFrame({"entity_id": ["E001"], "limit_amount": [1_000.0]}),
           "tie": pd.DataFrame(columns=["entity_id", "detail_total", "summary_total",
                                        "difference", "ties"])}
    ctx.update(overrides)
    return ctx


def test_sign_control_fires_on_a_negative_facility():
    frame = exposure_frame([
        ("E001", "Aditya", "TL", "INR", 500.0, "2026-01-31", "BBB"),
        ("E001", "Aditya", "WC", "INR", -250.0, "2026-01-31", "BBB"),
    ])
    raised = controls.ctl_08_sign_convention(context(frame))
    assert len(raised) == 1
    assert raised[0]["entity_id"] == "E001"
    assert raised[0]["severity"] == "high"


def test_sign_control_stays_quiet_when_everything_is_positive():
    frame = exposure_frame([
        ("E001", "Aditya", "TL", "INR", 500.0, "2026-01-31", "BBB"),
        ("E002", "Coastal", "WC", "USD", 250.0, "2026-01-31", "BB"),
    ])
    assert controls.ctl_08_sign_convention(context(frame)) == []


def test_duplicate_control_fires_only_on_the_repeated_facility():
    frame = exposure_frame([
        ("E001", "Aditya", "TL", "INR", 500.0, "2026-01-31", "BBB"),
        ("E001", "Aditya", "TL", "INR", 500.0, "2026-01-31", "BBB"),
        ("E001", "Aditya", "WC", "INR", 100.0, "2026-01-31", "BBB"),
    ])
    raised = controls.ctl_04_duplicate_facility_rows(context(frame))
    assert len(raised) == 1
    assert "TL" in raised[0]["observed_value"]


def test_key_hygiene_catches_a_trailing_space_and_ignores_a_clean_key():
    frame = exposure_frame([
        ("E001", "Aditya", "TL", "INR", 500.0, "2026-01-31", "BBB"),
        ("E002", "Coastal", "WC", "USD", 250.0, "2026-01-31", "BB"),
    ])
    frame.loc[0, "entity_id_raw"] = "E001 "
    raised = controls.ctl_02_entity_key_hygiene(context(frame))
    assert [r["entity_id"] for r in raised] == ["E001"]


def test_numeric_type_control_reads_the_string_as_written():
    frame = exposure_frame([
        ("E001", "Aditya", "TL", "INR", 1234567.89, "2026-01-31", "BBB"),
        ("E002", "Coastal", "WC", "USD", 250.0, "2026-01-31", "BB"),
    ])
    frame.loc[0, "exposure_amount_raw"] = "1,234,567.89"
    raised = controls.ctl_03_numeric_type_integrity(context(frame))
    assert len(raised) == 1
    assert raised[0]["entity_id"] == "E001"


def test_asof_date_control_fires_on_a_year_that_is_one_out():
    frame = exposure_frame([
        ("E001", "Aditya", "TL", "INR", 500.0, "2025-01-31", "BBB"),
        ("E002", "Coastal", "WC", "USD", 250.0, "2026-01-31", "BB"),
    ])
    raised = controls.ctl_05_asof_date_matches_period(context(frame))
    assert [r["entity_id"] for r in raised] == ["E001"]
    assert raised[0]["observed_value"] == "2025-01-31"


@pytest.mark.parametrize("difference, expected_break", [
    (0.99, False),
    (1.00, False),
    (1.01, True),
])
def test_tie_out_threshold_boundary(difference, expected_break):
    """1.00 is the tolerance and the catalogue says above it fails, so 1.00 itself ties."""
    exposures = pd.DataFrame({"entity_id": ["E001"], "exposure_amount": [1000.00 + difference]})
    summary = pd.DataFrame({"entity_id": ["E001"], "total_exposure": [1000.00]})
    tied = reconcile.tie_out(exposures, summary)
    assert bool(tied.loc[0, "ties"]) is not expected_break

    raised = controls.ctl_12_detail_ties_to_summary(context(exposure_frame([]), tie=tied))
    assert (len(raised) == 1) is expected_break


@pytest.mark.parametrize("prior, current, expected_breach", [
    (100_000_000.0, 115_000_000.0, False),
    (100_000_000.0, 400_000_000.0, True),
    (10_000_000.0, 20_000_000.0, False),
])
def test_movement_needs_both_the_percentage_and_the_absolute_size(prior, current,
                                                                  expected_breach):
    """The last case moves 100% but only by 10m, which is under the absolute floor."""
    current_tie = pd.DataFrame({"entity_id": ["E001"], "detail_total": [current]})
    prior_tie = pd.DataFrame({"entity_id": ["E001"], "detail_total": [prior]})
    moved = reconcile.movements(current_tie, prior_tie)
    assert bool(moved.loc[0, "breach"]) is expected_breach


def test_movement_decomposition_adds_back_to_the_total_change():
    current = exposure_frame([
        ("E001", "Aditya", "TL", "INR", 600.0, "2026-02-28", "BBB"),
        ("E001", "Aditya", "LC", "INR", 300.0, "2026-02-28", "BBB"),
    ])
    prior = exposure_frame([
        ("E001", "Aditya", "TL", "INR", 500.0, "2026-01-31", "BBB"),
        ("E001", "Aditya", "WC", "INR", 200.0, "2026-01-31", "BBB"),
    ])
    variance = reconcile.decompose_movement(current, prior)
    row = variance.iloc[0]
    assert row["like_for_like"] == pytest.approx(100.0)
    assert row["added"] == pytest.approx(300.0)
    assert row["removed"] == pytest.approx(-200.0)
    assert row["change"] == pytest.approx(200.0)


def test_reference_data_control_names_the_entity_with_no_limit():
    frame = exposure_frame([
        ("E001", "Aditya", "TL", "INR", 500.0, "2026-01-31", "BBB"),
        ("E091", "Unknown", "WC", "INR", 50.0, "2026-01-31", "NR"),
    ])
    raised = controls.ctl_16_reference_data_complete(context(frame))
    assert [r["entity_id"] for r in raised] == ["E091"]


def test_every_catalogue_control_has_an_implementation():
    catalogue = Path(__file__).resolve().parents[1] / "docs" / "control-catalogue.md"
    documented = {line.split()[1] for line in catalogue.read_text().splitlines()
                  if line.startswith("### CTL-")}
    implemented = {control_id for control_id, _, _ in controls.CONTROLS}
    assert documented == implemented
