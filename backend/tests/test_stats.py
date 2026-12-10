import pandas as pd
import pytest

from app import stats

from .helpers import HAND_SPEC, make_hourly, random_spec


def rows_by_label(rows):
    return {r["label"]: r for r in rows}


def test_wilson_interval_known_values():
    assert stats.wilson_interval(5, 10) == (23.7, 76.3)
    assert stats.wilson_interval(0, 0) == (None, None)
    low, high = stats.wilson_interval(0, 10)
    assert low == 0.0 and 0 < high < 35
    low, high = stats.wilson_interval(10, 10)
    assert high == 100.0 and low > 65


def test_is_crypto_symbol():
    assert stats.is_crypto_symbol("BTC-USD")
    assert stats.is_crypto_symbol("eth-usd")
    assert not stats.is_crypto_symbol("NQ=F")
    assert not stats.is_crypto_symbol("EURUSD=X")
    assert not stats.is_crypto_symbol("AAPL")


def test_day_boundary_uses_new_york_time():
    # 03:00 UTC on Jan 2 is 22:00 on Jan 1 in New York (UTC-5 in winter).
    idx = pd.DatetimeIndex(["2024-01-02 03:00", "2024-01-02 04:00"], tz="UTC")
    df = pd.DataFrame({"Open": [1, 1], "High": [2, 2], "Low": [0, 0], "Close": [1, 1]}, index=idx)
    daily = stats.daily_bars(stats.to_new_york(df, crypto=True))
    assert [d.strftime("%Y-%m-%d") for d in daily.index] == ["2024-01-01"]


def test_non_crypto_drops_weekend_bars():
    df = make_hourly(HAND_SPEC)
    kept = stats.to_new_york(df, crypto=False)
    assert set(kept.index.dayofweek) <= {0, 1, 2, 3, 4}
    assert len(kept) < len(df)
    assert len(stats.to_new_york(df, crypto=True)) == len(df)


def test_12h_block_aggregation():
    df = make_hourly(HAND_SPEC)
    blocks = stats.block_bars(stats.to_new_york(df, crypto=True)).set_index("date_label")
    am, pm = blocks.loc["2024-01-03 00:00"], blocks.loc["2024-01-03 12:00"]
    # Wed Jan 3: open 105, high 112 at 14:00, low 96 at 03:00, close 108.
    assert (am["Open"], am["High"], am["Low"]) == (105, 105, 96)
    assert (pm["High"], pm["Low"], pm["Close"]) == (112, 104, 108)
    assert len(blocks) == 16


def test_daily_sweep_counts_match_hand_calculation():
    daily = stats.add_sweeps(stats.daily_bars(stats.to_new_york(make_hourly(HAND_SPEC), crypto=True)))
    assert len(daily) == 5  # Jan 3..Jan 7 (first and last day dropped, then the first has no reference)

    bull_high = rows_by_label(stats.sweep_table(daily, "weekday", stats.WEEKDAYS_ALL, "bullish", "high"))
    assert (bull_high["Wednesday"]["count"], bull_high["Wednesday"]["total"]) == (1, 1)
    assert (bull_high["Friday"]["count"], bull_high["Friday"]["total"]) == (1, 1)
    assert (bull_high["Sunday"]["count"], bull_high["Sunday"]["total"]) == (1, 1)
    assert (bull_high["Monday"]["count"], bull_high["Monday"]["total"]) == (0, 0)
    assert bull_high["Monday"]["percentage"] == 0.0 and bull_high["Monday"]["ci_low"] is None

    bull_low = rows_by_label(stats.sweep_table(daily, "weekday", stats.WEEKDAYS_ALL, "bullish", "low"))
    assert bull_low["Wednesday"]["count"] == 0 and bull_low["Wednesday"]["total"] == 1
    assert bull_low["Friday"]["count"] == 1 and bull_low["Sunday"]["count"] == 1

    bear_low = rows_by_label(stats.sweep_table(daily, "weekday", stats.WEEKDAYS_ALL, "bearish", "low"))
    assert (bear_low["Thursday"]["count"], bear_low["Thursday"]["total"]) == (1, 1)
    assert bear_low["Thursday"]["dates"] == ["2024-01-04"]

    bear_high = rows_by_label(stats.sweep_table(daily, "weekday", stats.WEEKDAYS_ALL, "bearish", "high"))
    assert bear_high["Thursday"]["count"] == 0 and bear_high["Saturday"]["count"] == 0
    assert bear_high["Saturday"]["total"] == 1


def test_hourly_pivot_distribution_matches_hand_calculation():
    days = stats.day_pivots(stats.to_new_york(make_hourly(HAND_SPEC), crypto=True))
    assert list(days["date_label"]) == [f"2024-01-0{d}" for d in range(2, 8)]  # Jan 2..Jan 7

    bull_low = rows_by_label(stats.hourly_pivot_table(days, "bullish", "low"))
    # Bullish days: Jan 2, 3, 5, 7 with lows at 11:00, 03:00, 22:00, 06:00.
    assert bull_low["03:00"]["count"] == 1 and bull_low["03:00"]["total"] == 4
    assert bull_low["03:00"]["percentage"] == 25.0
    assert bull_low["22:00"]["dates"] == ["2024-01-05"]

    bear_high = rows_by_label(stats.hourly_pivot_table(days, "bearish", "high"))
    # Bearish days: Jan 4 and Jan 6 with highs at 02:00 and 05:00.
    assert bear_high["02:00"]["percentage"] == 50.0 and bear_high["05:00"]["count"] == 1
    assert sum(r["count"] for r in bear_high.values()) == 2


def test_build_report_shape_and_meta_for_crypto():
    report = stats.build_report(make_hourly(random_spec(45)), "BTC-USD", 365)
    assert report["meta"]["timezone"] == "America/New_York"
    assert report["meta"]["is_crypto"] is True
    assert report["meta"]["daily_observations"] == 45 - 3
    assert report["meta"]["block_observations"] == 90 - 3
    # The range describes complete days only: the first and last (partial) days are excluded.
    assert report["meta"]["first_day"] > report["meta"]["first_bar"][:10]
    assert report["meta"]["last_day"] < report["meta"]["last_bar"][:10]
    assert [r["label"] for r in report["daily_sweep"]["bullish"]["low"]] == stats.WEEKDAYS_ALL
    assert [r["label"] for r in report["block_12h"]["bearish"]["high"]] == ["00:00", "12:00"]
    assert len(report["hourly_pivot"]["bullish"]["low"]) == 24
    for section in ("daily_sweep", "block_12h", "hourly_pivot"):
        assert set(report[section]) == {"bullish", "bearish"}
        for trend in report[section].values():
            assert set(trend) == {"low", "high"}


def test_build_report_for_non_crypto_has_weekday_labels_only_and_survives_dst():
    # 2024-02-20 .. 2024-04-04 crosses the US spring-forward on 2024-03-10.
    df = make_hourly(random_spec(45), start="2024-02-20")
    report = stats.build_report(df, "NQ=F", 90)
    labels = [r["label"] for r in report["daily_sweep"]["bullish"]["low"]]
    assert labels == stats.WEEKDAYS_TRADING
    assert report["meta"]["is_crypto"] is False


def test_dst_day_is_a_single_day_with_23_bars():
    df = make_hourly(random_spec(6), start="2024-03-08")
    ny = stats.to_new_york(df, crypto=True)
    sizes = ny.groupby(ny.index.date).size()
    assert sizes[pd.Timestamp("2024-03-10").date()] == 23
    assert len(stats.daily_bars(ny)) == 6


def test_insufficient_data_raises():
    with pytest.raises(stats.InsufficientData):
        stats.build_report(make_hourly(HAND_SPEC), "BTC-USD", 30)


def test_results_do_not_depend_on_input_timezone():
    a = stats.build_report(make_hourly(random_spec(30), utc=True), "BTC-USD", 365)
    b = stats.build_report(make_hourly(random_spec(30), utc=False), "BTC-USD", 365)
    for key in ("daily_sweep", "block_12h", "hourly_pivot"):
        assert a[key] == b[key]


def test_duplicate_column_labels_do_not_break_the_pipeline():
    df = make_hourly(random_spec(45))
    dup = pd.concat([df, df[["Open"]]], axis=1)
    assert dup.columns.duplicated().any()
    with_dups = stats.build_report(dup, "NQ=F", 365)
    reference = stats.build_report(df, "NQ=F", 365)
    for key in ("daily_sweep", "block_12h", "hourly_pivot"):
        assert with_dups[key] == reference[key]
