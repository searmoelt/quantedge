import pandas as pd
import pytest
from fastapi.testclient import TestClient

from app import data, main

from .helpers import make_hourly, random_spec

client = TestClient(main.app)


@pytest.fixture(autouse=True)
def _fresh_cache():
    data.clear_cache()
    yield
    data.clear_cache()


def test_health():
    assert client.get("/api/health").json() == {"status": "ok"}


def test_stats_ok(monkeypatch):
    monkeypatch.setattr(data, "fetch_hourly", lambda symbol, days: make_hourly(random_spec(45)))
    res = client.get("/api/stats", params={"symbol": "BTC-USD", "days": 365})
    assert res.status_code == 200
    body = res.json()
    assert body["meta"]["symbol"] == "BTC-USD"
    assert set(body) == {"meta", "daily_sweep", "block_12h", "hourly_pivot"}


@pytest.mark.parametrize(
    "params",
    [
        {"symbol": "bad symbol!!"},
        {"symbol": "A" * 40},
        {"symbol": "BTC-USD", "days": 5},
        {"symbol": "BTC-USD", "days": 5000},
    ],
)
def test_stats_rejects_bad_input(params):
    assert client.get("/api/stats", params=params).status_code == 422


def test_download_failure_is_a_502_with_message(monkeypatch):
    def boom(symbol, days):
        raise data.DataUnavailable("Yahoo is down")

    monkeypatch.setattr(data, "fetch_hourly", boom)
    res = client.get("/api/stats", params={"symbol": "BTC-USD"})
    assert res.status_code == 502
    assert res.json()["detail"] == "Yahoo is down"


def test_too_little_data_is_a_422(monkeypatch):
    monkeypatch.setattr(data, "fetch_hourly", lambda symbol, days: make_hourly(random_spec(8)))
    res = client.get("/api/stats", params={"symbol": "BTC-USD"})
    assert res.status_code == 422
    assert "complete days" in res.json()["detail"]


def test_cors_allows_configured_origin_only():
    ok = client.get("/api/health", headers={"Origin": "http://localhost:3000"})
    assert ok.headers.get("access-control-allow-origin") == "http://localhost:3000"
    other = client.get("/api/health", headers={"Origin": "https://evil.example"})
    assert "access-control-allow-origin" not in other.headers


def test_cache_avoids_second_download(monkeypatch):
    calls = []

    def fake_download(symbol, **kwargs):
        calls.append(symbol)
        df = make_hourly(random_spec(5))
        return df

    import yfinance

    monkeypatch.setattr(yfinance, "download", fake_download)
    a = data.fetch_hourly("BTC-USD", 365)
    b = data.fetch_hourly("btc-usd", 365)
    assert len(calls) == 1
    assert a.equals(b) and a is not b  # callers get copies


def test_clean_flattens_multiindex_and_drops_nan():
    idx = pd.date_range("2024-01-01", periods=3, freq="h", tz="UTC")
    cols = pd.MultiIndex.from_product([["Open", "High", "Low", "Close", "Volume"], ["BTC-USD"]])
    raw = pd.DataFrame(1.0, index=idx, columns=cols)
    raw.iloc[1, 0] = float("nan")
    cleaned = data._clean(raw)
    assert list(cleaned.columns) == ["Open", "High", "Low", "Close"]
    assert len(cleaned) == 2


def test_clean_reports_missing_columns():
    raw = pd.DataFrame({"Open": [1.0]})
    with pytest.raises(data.DataUnavailable):
        data._clean(raw)


def test_unexpected_error_is_a_500_with_message_and_cors(monkeypatch):
    def boom(symbol, days):
        raise RuntimeError("kaboom")

    monkeypatch.setattr(data, "fetch_hourly", boom)
    res = client.get("/api/stats", params={"symbol": "BTC-USD"}, headers={"Origin": "http://localhost:3000"})
    assert res.status_code == 500
    assert "RuntimeError: kaboom" in res.json()["detail"]
    assert res.headers.get("access-control-allow-origin") == "http://localhost:3000"


def test_clean_handles_ticker_first_multiindex_and_duplicate_columns():
    idx = pd.date_range("2024-01-01", periods=3, freq="h", tz="UTC")
    cols = pd.MultiIndex.from_product([["NQ=F"], ["Open", "High", "Low", "Close", "Close", "Volume"]])
    raw = pd.DataFrame(1.0, index=idx, columns=cols)
    cleaned = data._clean(raw)
    assert list(cleaned.columns) == ["Open", "High", "Low", "Close"]
    assert not cleaned.columns.duplicated().any()


def test_clean_rejects_unknown_multiindex_layout():
    idx = pd.date_range("2024-01-01", periods=2, freq="h", tz="UTC")
    raw = pd.DataFrame(1.0, index=idx, columns=pd.MultiIndex.from_product([["a"], ["b", "c"]]))
    with pytest.raises(data.DataUnavailable):
        data._clean(raw)
