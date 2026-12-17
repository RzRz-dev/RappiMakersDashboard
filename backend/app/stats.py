import pandas as pd

TZ = "America/Bogota"

RULES = {"1min": "1min", "5min": "5min", "1h": "1h"}

def coerce_ts(ts):
    """Normalize str/datetime/Timestamp to tz-aware America/Bogota; None stays None."""
    if ts is None:
        return None
    ts = pd.Timestamp(ts)
    if ts.tzinfo is None:
        return ts.tz_localize(TZ)
    return ts.tz_convert(TZ)

_coerce_ts = coerce_ts

def filter_range(df, start=None, end=None):
    out = df
    if start is not None:
        out = out[out["timestamp"] >= _coerce_ts(start)]
    if end is not None:
        out = out[out["timestamp"] <= _coerce_ts(end)]
    return out.reset_index(drop=True)

def range_stats(df):
    if df.empty:
        return {"count": 0, "average": None, "median": None, "min_value": None,
                "min_at": None, "max_value": None, "max_at": None,
                "trend_pct": None, "first_at": None, "last_at": None}
    df = df.sort_values("timestamp").reset_index(drop=True)
    half = len(df) // 2
    if half == 0:
        trend = 0.0
    else:
        first_mean = df["value"].iloc[:half].mean()
        second_mean = df["value"].iloc[half:].mean()
        if first_mean == 0:
            trend = 0.0 if second_mean == 0 else None
        else:
            trend = float((second_mean - first_mean) / first_mean * 100)
    min_row = df.loc[df["value"].idxmin()]
    max_row = df.loc[df["value"].idxmax()]
    return {
        "count": int(len(df)), "average": float(df["value"].mean()),
        "median": float(df["value"].median()),
        "min_value": int(min_row["value"]), "min_at": min_row["timestamp"].isoformat(),
        "max_value": int(max_row["value"]), "max_at": max_row["timestamp"].isoformat(),
        "trend_pct": trend,
        "first_at": df["timestamp"].iloc[0].isoformat(),
        "last_at": df["timestamp"].iloc[-1].isoformat(),
    }

def _resample_values(df, granularity="1min", dropna=True):
    if granularity not in RULES:
        raise ValueError(
            f"Invalid granularity {granularity!r}; expected one of {sorted(RULES)}"
        )
    s = (
        df.sort_values("timestamp")
        .set_index("timestamp")["value"]
        .resample(RULES[granularity])
        .mean()
    )
    return s.dropna() if dropna else s

def resample_series(df, granularity="1min"):
    if granularity not in RULES:
        raise ValueError(
            f"Invalid granularity {granularity!r}; expected one of {sorted(RULES)}"
        )
    if df.empty:
        return []
    s = _resample_values(df, granularity, dropna=True)
    return [{"timestamp": ts.isoformat(), "value": float(v)} for ts, v in s.items()]

def hourly_profile(df):
    if df.empty:
        return [{"hour": h, "average": None} for h in range(24)]
    means = df.groupby(df["timestamp"].dt.hour)["value"].mean()
    return [{"hour": h, "average": (None if h not in means else float(means[h]))} for h in range(24)]

def daily_summary(df):
    if df.empty:
        return []
    g = df.groupby(df["timestamp"].dt.strftime("%Y-%m-%d"))["value"]
    out = g.agg(count="size", average="mean", median="median", min_value="min", max_value="max")
    return [{"date": d, **{k: (int(v) if k in ("count", "min_value", "max_value") else float(v))
             for k, v in row.items()}} for d, row in out.iterrows()]

def biggest_drops(df, n=5):
    if df.empty:
        return []
    # Keep NaN gap rows so diffs never compare across a gap: the first point
    # after a gap has NaN change and is excluded.
    s = _resample_values(df, "1min", dropna=False)
    series = s.rename("value").reset_index()
    if series.empty or len(series) < 2:
        return []
    series["before"] = series["value"].shift(1)
    series["change"] = series["value"] - series["before"]
    falls = series[series["change"] < 0].sort_values("change").head(n)
    return [{"at": r["timestamp"].isoformat(), "before": float(r["before"]), "after": float(r["value"]),
             "change_pct": float(r["change"] / r["before"] * 100) if r["before"] else 0.0}
            for _, r in falls.iterrows()]

def value_at(df, ts):
    if df.empty:
        return None
    ts = _coerce_ts(ts)
    df = df.sort_values("timestamp").reset_index(drop=True)
    row = df.loc[(df["timestamp"] - ts).abs().idxmin()]
    return {"timestamp": row["timestamp"].isoformat(), "value": int(row["value"])}
