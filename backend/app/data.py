"""Market data access (Yahoo Finance via yfinance) with a small in-memory cache.

yfinance is an unofficial scraper of Yahoo Finance, so downloads can fail or be
rate limited. Failures are raised as DataUnavailable and turned into a clear
HTTP error by the API layer instead of being swallowed.
"""

from __future__ import annotations

import os
import threading
import time
from datetime import datetime, timedelta, timezone

import pandas as pd

CACHE_TTL_SECONDS = int(os.getenv("CACHE_TTL_SECONDS", "900"))
MAX_CACHE_ENTRIES = 32
OHLC = ["Open", "High", "Low", "Close"]

_cache: dict[tuple[str, int], tuple[float, pd.DataFrame]] = {}
_lock = threading.Lock()


class DataUnavailable(Exception):
    """Raised when market data cannot be downloaded or is empty."""


def _clean(raw: pd.DataFrame) -> pd.DataFrame:
    """Normalise a yfinance result to plain Open/High/Low/Close columns.

    yfinance may return MultiIndex columns (price field and ticker in either order)
    and, depending on version and symbol, repeated labels. Duplicate column names
    break pandas' groupby aggregation, so keep the first occurrence of each.
    """
    df = raw.copy()
    if isinstance(df.columns, pd.MultiIndex):
        level = next(
            (i for i in range(df.columns.nlevels) if set(OHLC) <= set(df.columns.get_level_values(i))),
            None,
        )
        if level is None:
            raise DataUnavailable(f"Unexpected column layout from the data provider: {list(df.columns)[:6]}")
        df.columns = df.columns.get_level_values(level)
    df = df.loc[:, ~df.columns.duplicated()]
    missing = [c for c in OHLC if c not in df.columns]
    if missing:
        raise DataUnavailable(f"Downloaded data is missing columns: {', '.join(missing)}.")
    return df[OHLC].dropna()


def fetch_hourly(symbol: str, days: int) -> pd.DataFrame:
    """Download hourly OHLC bars for roughly the last `days` days (cached)."""
    key = (symbol.upper(), days)
    now = time.time()
    with _lock:
        hit = _cache.get(key)
        if hit and now - hit[0] < CACHE_TTL_SECONDS:
            return hit[1].copy()

    import yfinance as yf  # imported lazily so the pure stats code and tests do not need it

    end = datetime.now(timezone.utc)
    start = end - timedelta(days=days)
    try:
        raw = yf.download(
            symbol,
            start=start,
            end=end,
            interval="1h",
            progress=False,
            auto_adjust=False,
            threads=False,
        )
    except Exception as exc:  # network errors, rate limits, bad symbols
        raise DataUnavailable(f"Could not download data for {symbol}: {exc}") from exc

    df = _clean(raw)
    if df.empty:
        raise DataUnavailable(f"No hourly data was returned for {symbol}.")

    with _lock:
        if len(_cache) >= MAX_CACHE_ENTRIES:
            oldest = min(_cache, key=lambda k: _cache[k][0])
            _cache.pop(oldest, None)
        _cache[key] = (now, df)
    return df.copy()


def clear_cache() -> None:
    with _lock:
        _cache.clear()
