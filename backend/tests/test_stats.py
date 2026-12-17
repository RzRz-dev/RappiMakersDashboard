import pandas as pd
import pytest
from app.stats import (
    range_stats, biggest_drops, hourly_profile, filter_range,
    resample_series, daily_summary, value_at,
)

def sample_df():
    idx = pd.date_range("2026-02-01 00:00", periods=4, freq="1h", tz="America/Bogota")
    return pd.DataFrame({"timestamp": idx, "value": [10, 10, 20, 20]})

def test_range_stats_trend_and_extremes():
    s = range_stats(sample_df())
    assert s["count"] == 4 and s["average"] == 15.0
    assert s["max_value"] == 20 and s["min_value"] == 10
    assert s["trend_pct"] == 100.0  # second-half mean 20 vs first-half mean 10

def test_biggest_drops_finds_fall():
    idx = pd.date_range("2026-02-01 00:00", periods=5, freq="1min", tz="America/Bogota")
    df = pd.DataFrame({"timestamp": idx, "value": [100, 100, 50, 80, 60]})
    drops = biggest_drops(df, n=1)
    assert drops[0]["before"] == 100 and drops[0]["after"] == 50
    assert drops[0]["change_pct"] == -50.0

def test_empty_range_stats():
    empty = sample_df().iloc[0:0]
    assert range_stats(empty)["count"] == 0
    assert range_stats(empty)["average"] is None

def test_biggest_drops_ignores_gap():
    idx = pd.DatetimeIndex([
        pd.Timestamp("2026-02-01 00:00", tz="America/Bogota"),
        pd.Timestamp("2026-02-02 00:00", tz="America/Bogota"),
    ])
    df = pd.DataFrame({"timestamp": idx, "value": [100, 10]})
    assert biggest_drops(df) == []

def test_range_stats_order_independent():
    df = sample_df()
    expected = range_stats(df)
    assert range_stats(df.iloc[::-1]) == expected
    concatenated = pd.concat([df.iloc[2:], df.iloc[:2]])
    assert range_stats(concatenated) == expected

def test_range_stats_trend_when_first_half_zero():
    idx = pd.date_range("2026-02-01 00:00", periods=4, freq="1h", tz="America/Bogota")
    rising = pd.DataFrame({"timestamp": idx, "value": [0, 0, 10, 10]})
    assert range_stats(rising)["trend_pct"] is None
    flat_zero = pd.DataFrame({"timestamp": idx, "value": [0, 0, 0, 0]})
    assert range_stats(flat_zero)["trend_pct"] == 0.0

def test_filter_range_inclusive_boundaries_and_empty():
    df = sample_df()
    out = filter_range(df, start=df["timestamp"].iloc[1], end=df["timestamp"].iloc[2])
    assert list(out["value"]) == [10, 20]
    assert filter_range(df, start=df["timestamp"].iloc[3],
                        end=df["timestamp"].iloc[0]).empty

def test_filter_range_with_iso_string_bounds():
    df = sample_df()
    out = filter_range(df, start="2026-02-01 01:00", end="2026-02-01 02:00")
    assert list(out["value"]) == [10, 20]

def test_resample_series_hourly_mean_and_empty():
    idx = pd.DatetimeIndex([
        pd.Timestamp("2026-02-01 00:00", tz="America/Bogota"),
        pd.Timestamp("2026-02-01 00:30", tz="America/Bogota"),
    ])
    df = pd.DataFrame({"timestamp": idx, "value": [10, 20]})
    out = resample_series(df, "1h")
    assert len(out) == 1 and out[0]["value"] == 15.0
    assert resample_series(sample_df().iloc[0:0]) == []

def test_resample_series_invalid_granularity():
    with pytest.raises(ValueError, match="Invalid granularity"):
        resample_series(sample_df(), "2min")

def test_hourly_profile_missing_hours_and_empty():
    profile = hourly_profile(sample_df())
    assert len(profile) == 24
    assert profile[0] == {"hour": 0, "average": 10.0}
    assert profile[5] == {"hour": 5, "average": None}
    empty_profile = hourly_profile(sample_df().iloc[0:0])
    assert len(empty_profile) == 24
    assert all(entry["average"] is None for entry in empty_profile)

def test_daily_summary_two_days():
    idx = pd.DatetimeIndex([
        pd.Timestamp("2026-02-01 00:00", tz="America/Bogota"),
        pd.Timestamp("2026-02-01 01:00", tz="America/Bogota"),
        pd.Timestamp("2026-02-02 00:00", tz="America/Bogota"),
        pd.Timestamp("2026-02-02 01:00", tz="America/Bogota"),
    ])
    df = pd.DataFrame({"timestamp": idx, "value": [10, 20, 30, 60]})
    out = daily_summary(df)
    assert out[0] == {"date": "2026-02-01", "count": 2, "average": 15.0,
                      "median": 15.0, "min_value": 10, "max_value": 20}
    assert out[1] == {"date": "2026-02-02", "count": 2, "average": 45.0,
                      "median": 45.0, "min_value": 30, "max_value": 60}
    assert daily_summary(df.iloc[0:0]) == []

def test_value_at_exact_and_nearest():
    df = sample_df()
    exact = value_at(df, df["timestamp"].iloc[2])
    assert exact["value"] == 20
    assert exact["timestamp"] == df["timestamp"].iloc[2].isoformat()
    nearer_to_third = df["timestamp"].iloc[1] + pd.Timedelta(minutes=40)
    assert value_at(df, nearer_to_third)["value"] == 20
    nearer_to_second = df["timestamp"].iloc[1] + pd.Timedelta(minutes=10)
    assert value_at(df, nearer_to_second)["value"] == 10

def test_value_at_tz_naive_timestamp():
    df = sample_df()
    result = value_at(df, pd.Timestamp("2026-02-01 02:00"))
    assert result["value"] == 20
    assert result["timestamp"] == df["timestamp"].iloc[2].isoformat()
