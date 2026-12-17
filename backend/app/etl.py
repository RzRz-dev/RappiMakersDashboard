import csv, re
from datetime import datetime
from pathlib import Path
import pandas as pd

TS_FMT = "%a %b %d %Y %H:%M:%S GMT%z"
TZ = "America/Bogota"

def parse_header_timestamp(s: str) -> datetime:
    cleaned = re.sub(r"\s*\(.*\)$", "", s).strip()
    return datetime.strptime(cleaned, TS_FMT)

def read_wide_csv(path) -> dict[datetime, int]:
    out = {}
    with open(path, newline="", encoding="utf-8", errors="replace") as fh:
        reader = csv.reader(fh)
        header = next(reader)
        stamps = [parse_header_timestamp(c) for c in header[4:] if c.strip()]
        row = next(reader)
        for ts, raw in zip(stamps, row[4:]):
            if raw.strip() == "":
                continue
            out[ts] = int(float(raw))
    return out

def build_tidy_df(paths) -> pd.DataFrame:
    merged: dict[datetime, int] = {}
    for p in paths:
        for ts, val in read_wide_csv(p).items():
            if ts in merged and merged[ts] != val:
                raise ValueError(f"Conflicting values for {ts}: {merged[ts]} vs {val}")
            merged[ts] = val
    df = pd.DataFrame(sorted(merged.items()), columns=["timestamp", "value"])
    df["timestamp"] = pd.to_datetime(df["timestamp"]).dt.tz_convert(TZ)
    return df.reset_index(drop=True)

def load_tidy_csv(path) -> pd.DataFrame:
    df = pd.read_csv(path, parse_dates=["timestamp"])
    df["timestamp"] = pd.to_datetime(df["timestamp"], utc=True).dt.tz_convert(TZ)
    return df.sort_values("timestamp").reset_index(drop=True)
