import pandas as pd
import pytest
from fastapi.testclient import TestClient
from app.main import create_app

def sample_df():
    idx = pd.date_range("2026-02-01 00:00", periods=4, freq="1h", tz="America/Bogota")
    return pd.DataFrame({"timestamp": idx, "value": [10, 10, 20, 20]})

def test_dashboard_payload_shape():
    client = TestClient(create_app(sample_df()))
    r = client.get("/api/dashboard", params={"granularity": "1h"})
    assert r.status_code == 200
    body = r.json()
    assert set(body) == {"coverage", "range", "series", "hourly", "daily", "drops"}
    assert body["coverage"]["total_points"] == 4
    assert body["range"]["average"] == 15.0
    assert len(body["hourly"]) == 24

def test_dashboard_empty_range_is_200_not_error():
    client = TestClient(create_app(sample_df()))
    r = client.get("/api/dashboard", params={"start": "2027-01-01T00:00:00-05:00"})
    assert r.status_code == 200 and r.json()["range"]["count"] == 0

def test_dashboard_invalid_granularity_422():
    client = TestClient(create_app(sample_df()))
    assert client.get("/api/dashboard", params={"granularity": "1s"}).status_code == 422

def test_dashboard_invalid_date_422():
    client = TestClient(create_app(sample_df()))
    assert client.get("/api/dashboard", params={"start": "not-a-date"}).status_code == 422

def test_dashboard_start_after_end_422():
    client = TestClient(create_app(sample_df()))
    r = client.get("/api/dashboard", params={
        "start": "2026-02-01T02:00:00-05:00", "end": "2026-02-01T01:00:00-05:00"})
    assert r.status_code == 422

def test_dashboard_empty_start_422():
    client = TestClient(create_app(sample_df()))
    assert client.get("/api/dashboard", params={"start": ""}).status_code == 422

def test_dashboard_narrow_range_contract():
    client = TestClient(create_app(sample_df()))
    r = client.get("/api/dashboard", params={
        "start": "2026-02-01T01:00:00-05:00",
        "end": "2026-02-01T02:00:00-05:00",
        "granularity": "1h",
    })
    assert r.status_code == 200
    body = r.json()
    assert body["range"]["count"] == 2
    start, end = pd.Timestamp("2026-02-01T01:00:00-05:00"), pd.Timestamp("2026-02-01T02:00:00-05:00")
    assert body["series"]
    assert all(start <= pd.Timestamp(p["timestamp"]) <= end for p in body["series"])
    assert len(body["daily"]) == 1
    assert body["daily"][0]["date"] == "2026-02-01"
    assert body["daily"][0]["count"] == 4
    assert body["coverage"]["total_points"] == 4
    assert body["coverage"]["start"] == "2026-02-01T00:00:00-05:00"
    assert body["coverage"]["end"] == "2026-02-01T03:00:00-05:00"

def test_missing_data_path_fails_loud(monkeypatch):
    monkeypatch.setenv("DATA_PATH", "/nonexistent/series.csv")
    with pytest.raises(FileNotFoundError, match="DATA_PATH no existe"):
        create_app()
