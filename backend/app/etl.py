import csv
import re
from datetime import datetime

import pandas as pd

TS_FMT = "%a %b %d %Y %H:%M:%S GMT%z"
TZ = "America/Bogota"

def parse_header_timestamp(s: str) -> datetime:
    cleaned = re.sub(r"\s*\(.*\)$", "", s).strip()
    return datetime.strptime(cleaned, TS_FMT)

def read_wide_csv(path) -> dict[datetime, int]:
    out = {}
    seen = set()
    with open(path, newline="", encoding="utf-8", errors="replace") as fh:
        reader = csv.reader(fh)
        header = next(reader, None)
        if header is None:
            raise ValueError(f"{path}: empty file (no header row)")
        row = next(reader, None)
        if row is None:
            raise ValueError(f"{path}: missing data row (header only)")
        if next(reader, None) is not None:
            raise ValueError(f"{path}: unexpected second data row")
        if len(row) != len(header):
            raise ValueError(
                f"{path}: data row length {len(row)} != header length {len(header)}"
            )
        for header_cell, raw in zip(header[4:], row[4:]):
            if header_cell.strip() == "":
                continue
            ts = parse_header_timestamp(header_cell)
            if ts in seen:
                raise ValueError(f"{path}: duplicate timestamp {ts} within file")
            seen.add(ts)
            if raw.strip() == "":
                continue
            try:
                value = float(raw)
            except ValueError:
                raise ValueError(
                    f"{path}: non-numeric value {raw!r} for {ts}"
                ) from None
            if not value.is_integer():
                raise ValueError(f"{path}: non-integral value {raw!r} for {ts}")
            out[ts] = int(value)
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
