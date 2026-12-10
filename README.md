# QuantEdge

Descriptive statistics on **liquidity sweeps** in New York time: how often does price trade beyond the
previous day's (or previous 12-hour block's) high or low, and in which hour of the day do the daily high and
low form? Built with a FastAPI backend (pandas, yfinance) and a Next.js / TypeScript / Recharts frontend.

> **Not trading advice.** QuantEdge describes what happened in a historical sample. It does not forecast
> anything, and it is not an edge by itself. Every number is shown with its sample size and a 95% interval
> because small samples are noisy.

<!-- Add real screenshots (taken with live data) to docs/ and link them here. -->

## What it measures

| Module | Question | Percentage means |
|---|---|---|
| **Daily sweep** | Did the day trade below the previous day's low (or above its high)? | sweeps / days with that trend, per weekday |
| **12H block sweep** | Same, for 00:00-11:59 and 12:00-23:59 New York blocks vs the previous block | sweeps / blocks with that trend |
| **Hourly pivot** | In which New York hour did the day's low (or high) form? | days with the pivot in that hour / days with that trend |

A period is **bullish** if its close is above its open, otherwise **bearish**.

## Method and limits

- **Time zone.** Everything is computed from hourly bars converted to `America/New_York` (DST handled by
  pandas/zoneinfo). A "day" is a New York *calendar* day (00:00-23:59), **not** an exchange session. For futures
  such as `NQ=F` this differs from the CME session that opens at 18:00 the evening before.
- **Weekends.** Crypto symbols (`BTC-USD`, ...) trade seven days a week. For every other symbol, weekend bars are
  discarded.
- **Partial periods.** The first and last day or block of the download window are dropped because they are cut
  in half, plus one more at the start because it has no previous period to compare with.
- **Uncertainty.** Percentages come with a 95% Wilson score interval. Bars with fewer than 10 observations are
  faded and flagged. With one year of data, a weekday-and-trend bucket often holds only 10-30 observations.
- **Data source.** [yfinance](https://github.com/ranaroussi/yfinance) is an unofficial Yahoo Finance scraper.
  Hourly history is limited to roughly 730 days, downloads can fail or be rate limited (especially from cloud
  hosts), and data quality is not guaranteed. Failures are returned as a clear `502` and shown in the UI.
  Results are cached for 15 minutes.
- **Data source terms.** Check Yahoo's terms before using this beyond personal or educational purposes.

## Architecture

```
backend/    FastAPI app (app/main.py), pure statistics (app/stats.py), data access + cache (app/data.py), pytest suite
frontend/   Next.js 16 (App Router), TypeScript, Tailwind 4, Recharts
```

`app/stats.py` has no network access, so every calculation is unit-tested against hand-computed examples with
synthetic data (day boundaries, DST day with 23 bars, weekend handling, sweep counts, pivot hours, intervals).

### API

`GET /api/stats?symbol=BTC-USD&days=365`

- `symbol`: Yahoo Finance symbol (letters, digits, `= - . ^`, max 15 characters)
- `days`: lookback, 30-700

Returns `meta` (range, observation counts, time zone) plus `daily_sweep`, `block_12h` and `hourly_pivot`, each
as `{ bullish | bearish: { low | high: [ { label, count, total, percentage, ci_low, ci_high, dates } ] } }`.

Errors: `422` invalid input or too little data, `502` data provider failure.
`GET /api/health` returns `{"status": "ok"}`. Interactive docs are at `/docs`.

## Run locally

Requirements: Python 3.11+ and Node 20+.

```bash
# backend
cd backend
python -m venv .venv && source .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -r requirements-dev.txt
uvicorn app.main:app --reload                          # http://127.0.0.1:8000

# frontend (second terminal)
cd frontend
cp .env.example .env.local                             # NEXT_PUBLIC_API_URL=http://127.0.0.1:8000
npm install
npm run dev                                            # http://localhost:3000
```

## Tests and checks

```bash
cd backend && pytest                  # statistics, API, cache and data-cleaning tests
cd frontend && npm run typecheck && npm run lint && npm run build
```

## Deploy

- **Backend (e.g. Render web service).** Root directory `backend`, build command
  `pip install -r requirements.txt`, start command `uvicorn app.main:app --host 0.0.0.0 --port $PORT`.
  Set `ALLOWED_ORIGINS` to your frontend URL (comma separated). On free tiers the service sleeps, so the first
  request after a pause is slow.
- **Frontend (e.g. Vercel).** Root directory `frontend`, environment variable `NEXT_PUBLIC_API_URL` set to the
  backend URL.

## Possible extensions

Session-based days (for example the CME futures session), a CSV/Parquet data source that does not depend on
Yahoo, conditional statistics (for example sweeps after a sweep), and a persistent cache.

## Configuration

| Variable | Where | Default | Purpose |
|---|---|---|---|
| `ALLOWED_ORIGINS` | backend | `http://localhost:3000,http://127.0.0.1:3000` | CORS allow-list |
| `CACHE_TTL_SECONDS` | backend | `900` | how long downloaded data is cached |
| `NEXT_PUBLIC_API_URL` | frontend | `http://127.0.0.1:8000` | where the UI sends API requests |
