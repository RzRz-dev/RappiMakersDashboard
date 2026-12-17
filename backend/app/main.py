import os
from pathlib import Path
import pandas as pd
from fastapi import FastAPI, HTTPException
from app.etl import load_tidy_csv
from app.stats import RULES, filter_range, range_stats, resample_series, hourly_profile, daily_summary, biggest_drops

DATA_PATH_DEFAULT = Path(__file__).resolve().parents[1] / "data" / "series.csv"
EMPTY_DF = pd.DataFrame({"timestamp": pd.Series(dtype="datetime64[ns, America/Bogota]"), "value": pd.Series(dtype="int64")})

def _load_default_df():
    path = os.getenv("DATA_PATH") or str(DATA_PATH_DEFAULT)
    return load_tidy_csv(path) if Path(path).exists() else EMPTY_DF

def _parse_ts(value):
    if value is None:
        return None
    try:
        ts = pd.Timestamp(value)
    except Exception:
        raise HTTPException(status_code=422, detail=f"Fecha inválida: {value}")
    if ts.tzinfo is None:
        ts = ts.tz_localize("America/Bogota")
    return ts.tz_convert("America/Bogota")

def create_app(df=None):
    data = _load_default_df() if df is None else df
    app = FastAPI(title="Rappi Availability API")

    @app.get("/health")
    def health():
        return {"status": "ok", "points": int(len(data))}

    @app.get("/api/dashboard")
    def dashboard(start: str | None = None, end: str | None = None, granularity: str = "1min"):
        if granularity not in RULES:
            raise HTTPException(status_code=422, detail="granularity debe ser 1min, 5min o 1h")
        s, e = _parse_ts(start), _parse_ts(end)
        if s is not None and e is not None and s > e:
            raise HTTPException(status_code=422, detail="start debe ser <= end")
        filtered = filter_range(data, s, e)
        return {
            "coverage": {
                "start": data["timestamp"].iloc[0].isoformat() if len(data) else None,
                "end": data["timestamp"].iloc[-1].isoformat() if len(data) else None,
                "total_points": int(len(data)),
            },
            "range": range_stats(filtered),
            "series": resample_series(filtered, granularity),
            "hourly": hourly_profile(filtered),
            "daily": daily_summary(data),
            "drops": biggest_drops(filtered, n=5),
        }

    return app

app = create_app()
