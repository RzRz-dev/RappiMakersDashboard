from pathlib import Path
from app.etl import build_tidy_df

FIX = Path(__file__).parent / "fixtures"

def test_overlapping_boundary_merges_once():
    df = build_tidy_df([FIX / "wide_a.csv", FIX / "wide_b.csv"])
    assert list(df["value"]) == [37, 195, 451, 489]
    assert df["timestamp"].is_monotonic_increasing
