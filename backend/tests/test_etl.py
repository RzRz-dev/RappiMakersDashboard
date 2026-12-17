from datetime import timedelta
from pathlib import Path

import pytest

from app.etl import build_tidy_df, load_tidy_csv

FIX = Path(__file__).parent / "fixtures"

def test_overlapping_boundary_merges_once():
    df = build_tidy_df([FIX / "wide_a.csv", FIX / "wide_b.csv"])
    assert list(df["value"]) == [37, 195, 451, 489]
    assert df["timestamp"].is_monotonic_increasing


TS1 = "Sun Feb 01 2026 06:11:20 GMT-0500 (hora estándar de Colombia)"
TS2 = "Sun Feb 01 2026 06:11:30 GMT-0500 (hora estándar de Colombia)"
TS3 = "Sun Feb 01 2026 06:11:40 GMT-0500 (hora estándar de Colombia)"
HEADER_CELLS = ["Plot name", "metric (sf_metric)", "Value Prefix", "Value Suffix"]
ROW_CELLS = ["NOW", "synthetic_monitoring_visible_stores", "", ""]


def _write_wide(path, timestamps, values):
    header = ",".join([*HEADER_CELLS, *timestamps])
    row = ",".join([*ROW_CELLS, *values])
    path.write_text(f"{header}\n{row}\n", encoding="utf-8")
    return path


def test_conflicting_timestamp_across_files_raises(tmp_path):
    a = _write_wide(tmp_path / "a.csv", [TS1], ["37"])
    b = _write_wide(tmp_path / "b.csv", [TS1], ["38"])
    with pytest.raises(ValueError, match="Conflicting"):
        build_tidy_df([a, b])


def test_empty_value_cell_skipped_without_shifting(tmp_path):
    path = _write_wide(tmp_path / "wide.csv", [TS1, TS2, TS3], ["37", "", "451"])
    df = build_tidy_df([path])
    assert list(df["value"]) == [37, 451]
    assert list(df["timestamp"].dt.strftime("%H:%M:%S")) == ["06:11:20", "06:11:40"]


def test_blank_header_cell_skipped_without_shifting(tmp_path):
    path = _write_wide(tmp_path / "wide.csv", [TS1, "", TS3], ["37", "195", "451"])
    df = build_tidy_df([path])
    assert list(df["value"]) == [37, 451]
    assert list(df["timestamp"].dt.strftime("%H:%M:%S")) == ["06:11:20", "06:11:40"]


def test_timestamps_are_tz_aware_america_bogota():
    df = build_tidy_df([FIX / "wide_a.csv", FIX / "wide_b.csv"])
    first = df["timestamp"].iloc[0]
    assert str(df["timestamp"].dtype.tz) == "America/Bogota"
    assert first.utcoffset() == timedelta(hours=-5)
    assert first.isoformat() == "2026-02-01T06:11:20-05:00"
    assert first.replace(tzinfo=None).strftime("%Y-%m-%d %H:%M:%S") == "2026-02-01 06:11:20"


def test_load_tidy_csv_round_trip_preserves_values_and_tz(tmp_path):
    df = build_tidy_df([FIX / "wide_a.csv", FIX / "wide_b.csv"])
    out = tmp_path / "series.csv"
    df.to_csv(out, index=False)
    loaded = load_tidy_csv(out)
    assert list(loaded["value"]) == [37, 195, 451, 489]
    assert str(loaded["timestamp"].dtype.tz) == "America/Bogota"
    assert loaded["timestamp"].iloc[0].utcoffset() == timedelta(hours=-5)
    assert (loaded["timestamp"] == df["timestamp"]).all()


def test_duplicate_timestamp_within_file_raises(tmp_path):
    path = _write_wide(tmp_path / "wide.csv", [TS1, TS1], ["37", "37"])
    with pytest.raises(ValueError, match="duplicate timestamp"):
        build_tidy_df([path])


def test_row_length_mismatch_raises(tmp_path):
    path = _write_wide(tmp_path / "wide.csv", [TS1, TS2], ["37"])
    with pytest.raises(ValueError, match="length"):
        build_tidy_df([path])


def test_non_integral_value_raises(tmp_path):
    path = _write_wide(tmp_path / "wide.csv", [TS1], ["37.5"])
    with pytest.raises(ValueError, match="non-integral"):
        build_tidy_df([path])
