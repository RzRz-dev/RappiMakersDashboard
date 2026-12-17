import pandas as pd
from app.stats import range_stats, biggest_drops, hourly_profile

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
