"""Synthetic hourly data used by the tests (no network needed)."""

from __future__ import annotations

import numpy as np
import pandas as pd

NY = "America/New_York"


def make_hourly(spec, start="2024-01-01", utc=True) -> pd.DataFrame:
    """Build hourly bars from per-day specs.

    spec: list of (open, high, low, close, high_hour, low_hour), one per New York
    calendar day starting at `start`. All bars are flat at the day's midpoint
    except the first bar's open, the last bar's close and the two bars that
    carry the day's high and low, so every number is known exactly.
    """
    frames = []
    first_day = pd.Timestamp(start)
    for i, (o, h, l, c, hh, lh) in enumerate(spec):
        day0 = (first_day + pd.Timedelta(days=i)).tz_localize(NY)
        day1 = (first_day + pd.Timedelta(days=i + 1)).tz_localize(NY)
        idx = pd.date_range(day0, day1, freq="h", inclusive="left")
        n = len(idx)
        mid = (h + l) / 2
        opens = np.full(n, mid, dtype=float)
        closes = np.full(n, mid, dtype=float)
        opens[0] = o
        closes[-1] = c
        highs = np.maximum(opens, closes)
        lows = np.minimum(opens, closes)
        highs[min(hh, n - 1)] = h
        lows[min(lh, n - 1)] = l
        frames.append(pd.DataFrame({"Open": opens, "High": highs, "Low": lows, "Close": closes}, index=idx))
    df = pd.concat(frames)
    return df.tz_convert("UTC") if utc else df


# Eight days starting Monday 2024-01-01 (the first and last are partial-period
# placeholders that the pipeline drops). Expected results are worked out by hand
# in the tests.
HAND_SPEC = [
    # open, high, low, close, high_hour, low_hour
    (100, 108, 98, 102, 10, 11),   # Mon Jan 1  (dropped: first day)
    (100, 110, 95, 105, 10, 11),   # Tue Jan 2  (reference for Jan 3)
    (105, 112, 96, 108, 14, 3),    # Wed Jan 3  bullish, high swept, low not
    (108, 111, 94, 100, 2, 15),    # Thu Jan 4  bearish, low swept
    (100, 113, 93, 110, 9, 22),    # Fri Jan 5  bullish, high and low swept
    (110, 112, 100, 101, 5, 20),   # Sat Jan 6  bearish, nothing swept
    (101, 115, 99, 114, 16, 6),    # Sun Jan 7  bullish, high and low swept
    (114, 116, 100, 110, 10, 11),  # Mon Jan 8  (dropped: last day)
]


def random_spec(days: int, seed: int = 7):
    """Longer deterministic dataset with valid OHLC, for pipeline-level tests."""
    rng = np.random.default_rng(seed)
    spec = []
    price = 100.0
    for _ in range(days):
        low = price - rng.uniform(1, 4)
        high = price + rng.uniform(1, 4)
        o = rng.uniform(low + 0.1, high - 0.1)
        c = rng.uniform(low + 0.1, high - 0.1)
        spec.append((o, high, low, c, int(rng.integers(0, 24)), int(rng.integers(0, 24))))
        price = c
    return spec
