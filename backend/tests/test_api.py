import pandas as pd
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
