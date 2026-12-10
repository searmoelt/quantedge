"""QuantEdge API: liquidity-sweep statistics for any Yahoo Finance symbol."""

from __future__ import annotations

import logging
import os

from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware

from . import data, stats

logger = logging.getLogger("quantedge")

SYMBOL_PATTERN = r"^[A-Za-z0-9=\-\.\^]{1,15}$"

app = FastAPI(
    title="QuantEdge API",
    version="1.0.0",
    description="Descriptive liquidity-sweep statistics in New York time.",
)

# Comma-separated list of allowed frontend origins, e.g. "https://my-app.vercel.app".
allowed_origins = [
    o.strip()
    for o in os.getenv("ALLOWED_ORIGINS", "http://localhost:3000,http://127.0.0.1:3000").split(",")
    if o.strip()
]
app.add_middleware(
    CORSMiddleware,
    allow_origins=allowed_origins,
    allow_methods=["GET"],
    allow_headers=["*"],
)


@app.get("/api/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/api/stats")
def get_stats(
    symbol: str = Query("BTC-USD", pattern=SYMBOL_PATTERN, description="Yahoo Finance symbol, e.g. BTC-USD or NQ=F"),
    days: int = Query(365, ge=30, le=700, description="Lookback in days (hourly data is limited to ~730 days)"),
) -> dict:
    try:
        hourly = data.fetch_hourly(symbol, days)
        return stats.build_report(hourly, symbol, days)
    except data.DataUnavailable as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc
    except stats.InsufficientData as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except Exception as exc:
        # Raised as an HTTPException so the response still carries CORS headers and the UI can show it.
        logger.exception("Unexpected error while computing statistics for %s", symbol)
        raise HTTPException(status_code=500, detail=f"Unexpected error: {type(exc).__name__}: {exc}") from exc
