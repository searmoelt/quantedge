"""Pure statistics functions for QuantEdge.

Everything here works on a DataFrame of hourly OHLC bars and has no network
access, so it can be unit-tested with synthetic data.

Conventions
-----------
* All bars are converted to New York time (America/New_York) first.
* A "day" is a calendar day in New York (00:00-23:59), not an exchange session.
* A "12H block" is 00:00-11:59 or 12:00-23:59 New York time.
* The first and last period of each series are dropped because the download
  window usually cuts them in half, which would bias their high/low.
* A "sweep" means a period traded beyond the previous period's high or low.
* A period is "bullish" when Close > Open, otherwise "bearish".
"""

from __future__ import annotations

import math
import re
from datetime import datetime, timezone
from typing import Any

import numpy as np
import pandas as pd

NY_TZ = "America/New_York"

WEEKDAYS_ALL = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
WEEKDAYS_TRADING = WEEKDAYS_ALL[:5]
BLOCK_LABELS = ["00:00", "12:00"]
HOUR_LABELS = [f"{h:02d}:00" for h in range(24)]

MIN_DAILY_OBSERVATIONS = 20

_CRYPTO_RE = re.compile(r"^[A-Z0-9]{2,10}-(USD|USDT|EUR|GBP|BTC)$")


class InsufficientData(Exception):
    """Raised when there is not enough clean data to produce statistics."""


def is_crypto_symbol(symbol: str) -> bool:
    """Crypto pairs on Yahoo Finance look like BTC-USD and trade 7 days a week."""
    return bool(_CRYPTO_RE.match(symbol.upper()))


def wilson_interval(successes: int, total: int, z: float = 1.96) -> tuple[float | None, float | None]:
    """95% Wilson score interval for a proportion, returned in percent."""
    if total <= 0:
        return None, None
    p = successes / total
    denom = 1 + z * z / total
    centre = (p + z * z / (2 * total)) / denom
    half = z * math.sqrt(p * (1 - p) / total + z * z / (4 * total * total)) / denom
    return round(max(0.0, centre - half) * 100, 1), round(min(1.0, centre + half) * 100, 1)


def _row(label: str, count: int, total: int, dates: list[str]) -> dict[str, Any]:
    ci_low, ci_high = wilson_interval(count, total)
    return {
        "label": label,
        "count": int(count),
        "total": int(total),
        "percentage": round(count / total * 100, 1) if total else 0.0,
        "ci_low": ci_low,
        "ci_high": ci_high,
        "dates": dates,
    }


def to_new_york(df: pd.DataFrame, crypto: bool) -> pd.DataFrame:
    """Return a sorted, de-duplicated copy indexed in New York time.

    For non-crypto symbols, weekend bars are dropped (they are partial Sunday
    evening sessions that would otherwise form a one-off "day").
    """
    out = df.loc[:, ~df.columns.duplicated()].copy()  # repeated column names break groupby
    if out.index.tz is None:
        out.index = out.index.tz_localize("UTC")
    out.index = out.index.tz_convert(NY_TZ)
    out = out[~out.index.duplicated(keep="first")].sort_index()
    if not crypto:
        out = out[out.index.dayofweek < 5]
    return out


def daily_bars(df_ny: pd.DataFrame) -> pd.DataFrame:
    """Aggregate hourly bars into New York calendar days."""
    grouped = df_ny.groupby(df_ny.index.date)
    daily = grouped.agg(
        Open=("Open", "first"),
        High=("High", "max"),
        Low=("Low", "min"),
        Close=("Close", "last"),
    )
    daily.index = pd.to_datetime(daily.index)
    daily["weekday"] = daily.index.day_name()
    daily["date_label"] = daily.index.strftime("%Y-%m-%d")
    return daily


def block_bars(df_ny: pd.DataFrame) -> pd.DataFrame:
    """Aggregate hourly bars into 12H blocks (00:00-11:59 and 12:00-23:59 NY)."""
    tmp = df_ny.assign(_date=df_ny.index.date, _pm=(df_ny.index.hour >= 12))
    grouped = tmp.groupby(["_date", "_pm"], sort=True)
    blocks = grouped.agg(
        Open=("Open", "first"),
        High=("High", "max"),
        Low=("Low", "min"),
        Close=("Close", "last"),
    ).reset_index()
    blocks["block"] = np.where(blocks["_pm"], "12:00", "00:00")
    blocks["date_label"] = blocks["_date"].astype(str) + " " + blocks["block"]
    return blocks.drop(columns=["_date", "_pm"]).reset_index(drop=True)


def add_sweeps(bars: pd.DataFrame) -> pd.DataFrame:
    """Drop the partial first/last period, then flag sweeps of the previous period."""
    trimmed = bars.iloc[1:-1].copy() if len(bars) > 2 else bars.iloc[0:0].copy()
    if trimmed.empty:
        return trimmed
    # The previous period for the first kept row is the dropped (partial) one,
    # so that row cannot be evaluated either.
    trimmed["prev_high"] = trimmed["High"].shift(1)
    trimmed["prev_low"] = trimmed["Low"].shift(1)
    trimmed["trend"] = np.where(trimmed["Close"] > trimmed["Open"], "bullish", "bearish")
    trimmed["high_swept"] = trimmed["High"] > trimmed["prev_high"]
    trimmed["low_swept"] = trimmed["Low"] < trimmed["prev_low"]
    return trimmed.iloc[1:]


def sweep_table(
    bars: pd.DataFrame, group_col: str, labels: list[str], trend: str, pivot: str
) -> list[dict[str, Any]]:
    """For periods with the given trend, how often was the previous high/low swept?

    The percentage is sweeps / periods with that trend, per group label.
    """
    flag = "low_swept" if pivot == "low" else "high_swept"
    subset = bars[bars["trend"] == trend] if not bars.empty else bars
    rows = []
    for label in labels:
        grp = subset[subset[group_col] == label] if not subset.empty else subset
        hits = grp[grp[flag]] if not grp.empty else grp
        rows.append(_row(label, len(hits), len(grp), hits["date_label"].tolist() if not hits.empty else []))
    return rows


def day_pivots(df_ny: pd.DataFrame) -> pd.DataFrame:
    """For each complete NY day: trend and the hour (NY) of the day's high and low."""
    records = []
    for day, grp in df_ny.groupby(df_ny.index.date):
        records.append(
            {
                "date_label": day.strftime("%Y-%m-%d"),
                "trend": "bullish" if grp["Close"].iloc[-1] > grp["Open"].iloc[0] else "bearish",
                "high_hour": int(grp["High"].idxmax().hour),
                "low_hour": int(grp["Low"].idxmin().hour),
            }
        )
    days = pd.DataFrame(records, columns=["date_label", "trend", "high_hour", "low_hour"])
    return days.iloc[1:-1].reset_index(drop=True) if len(days) > 2 else days.iloc[0:0]


def hourly_pivot_table(days: pd.DataFrame, trend: str, pivot: str) -> list[dict[str, Any]]:
    """Among days with the given trend, in which NY hour did the day's high/low form?

    The percentage is days with the pivot in that hour / all days with that trend.
    """
    col = "low_hour" if pivot == "low" else "high_hour"
    subset = days[days["trend"] == trend] if not days.empty else days
    total = len(subset)
    rows = []
    for hour in range(24):
        hits = subset[subset[col] == hour] if total else subset
        rows.append(_row(HOUR_LABELS[hour], len(hits), total, hits["date_label"].tolist() if total else []))
    return rows


def _both_pivots(fn, *args) -> dict[str, dict[str, list[dict[str, Any]]]]:
    return {
        trend: {pivot: fn(*args, trend, pivot) for pivot in ("low", "high")}
        for trend in ("bullish", "bearish")
    }


def build_report(df_hourly: pd.DataFrame, symbol: str, days_requested: int) -> dict[str, Any]:
    """Build the full API response from hourly OHLC data."""
    crypto = is_crypto_symbol(symbol)
    df_ny = to_new_york(df_hourly, crypto)
    if df_ny.empty:
        raise InsufficientData("No usable hourly bars after cleaning.")

    daily = add_sweeps(daily_bars(df_ny))
    if len(daily) < MIN_DAILY_OBSERVATIONS:
        raise InsufficientData(
            f"Only {len(daily)} complete days of data; at least {MIN_DAILY_OBSERVATIONS} are needed."
        )
    blocks = add_sweeps(block_bars(df_ny))
    pivots = day_pivots(df_ny)

    weekdays = WEEKDAYS_ALL if crypto else WEEKDAYS_TRADING
    return {
        "meta": {
            "symbol": symbol.upper(),
            "is_crypto": crypto,
            "timezone": NY_TZ,
            "days_requested": days_requested,
            "first_day": str(daily["date_label"].iloc[0]),
            "last_day": str(daily["date_label"].iloc[-1]),
            "first_bar": df_ny.index[0].isoformat(),
            "last_bar": df_ny.index[-1].isoformat(),
            "hourly_bars": int(len(df_ny)),
            "daily_observations": int(len(daily)),
            "block_observations": int(len(blocks)),
            "generated_at": datetime.now(timezone.utc).isoformat(),
        },
        "daily_sweep": _both_pivots(sweep_table, daily, "weekday", weekdays),
        "block_12h": _both_pivots(sweep_table, blocks, "block", BLOCK_LABELS),
        "hourly_pivot": _both_pivots(hourly_pivot_table, pivots),
    }
