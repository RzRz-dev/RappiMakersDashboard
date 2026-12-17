import os
from pathlib import Path
import pandas as pd
from fastapi import FastAPI, HTTPException
from fastapi.staticfiles import StaticFiles
from app.etl import load_tidy_csv
from app.chat import ChatRequest, ChatResponse, answer_chat
from app.stats import RULES, coerce_ts, filter_range, range_stats, resample_series, hourly_profile, daily_summary, biggest_drops

DATA_PATH_DEFAULT = Path(__file__).resolve().parents[1] / "data" / "series.csv"

def _load_default_df():
    path = os.getenv("DATA_PATH") or str(DATA_PATH_DEFAULT)
    if not Path(path).exists():
        raise FileNotFoundError(f"DATA_PATH no existe: {path}")
    return load_tidy_csv(path)

def _parse_ts(value):
    if value is None:
        return None
    try:
        ts = coerce_ts(value)
    except Exception:
        raise HTTPException(status_code=422, detail=f"Fecha inválida: {value}")
    if pd.isna(ts):
        raise HTTPException(status_code=422, detail="Fecha inválida: valor vacío o NaT")
    return ts

def create_app(df=None):
    data = (_load_default_df() if df is None else df).sort_values("timestamp").reset_index(drop=True)
    daily_full = daily_summary(data)
    coverage = {
        "start": data["timestamp"].iloc[0].isoformat() if len(data) else None,
        "end": data["timestamp"].iloc[-1].isoformat() if len(data) else None,
        "total_points": int(len(data)),
    }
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
            "coverage": coverage,
            "range": range_stats(filtered),
            "series": resample_series(filtered, granularity),
            "hourly": hourly_profile(filtered),
            "daily": daily_full,
            "drops": biggest_drops(filtered, n=5),
        }

    @app.post("/api/chat", response_model=ChatResponse)
    def chat(req: ChatRequest):
        s, e = _parse_ts(req.start), _parse_ts(req.end)
        if s is not None and e is not None and s > e:
            raise HTTPException(status_code=422, detail="start debe ser <= end")
        return answer_chat(req.question, data, s, e)

    static_dir = Path(__file__).resolve().parents[1] / "static"
    if static_dir.exists():
        app.mount("/", StaticFiles(directory=str(static_dir), html=True), name="static")

    return app

app = create_app()
