"""Price data and the fund universe (owner: Parth).

Everything reads the committed snapshot in data/prices.csv, so an audit run
today and one next week give the same answer unless someone deliberately
refreshes the data. The fingerprint goes into every report.
"""
from __future__ import annotations

import hashlib
import json
from functools import lru_cache
from pathlib import Path

import pandas as pd

DATA_DIR = Path(__file__).resolve().parents[1] / "data"
PRICES_CSV = DATA_DIR / "prices.csv"
UNIVERSE_JSON = DATA_DIR / "universe.json"

TRADING_DAYS = 252


@lru_cache(maxsize=1)
def load_universe() -> dict:
    u = json.loads(UNIVERSE_JSON.read_text())
    seen = set()
    for a in u["assets"]:
        for key in ("ticker", "name", "group", "expected_return"):
            if key not in a:
                raise ValueError(f"universe.json: asset {a} is missing '{key}'")
        if a["ticker"] in seen:
            raise ValueError(f"universe.json: duplicate ticker {a['ticker']}")
        seen.add(a["ticker"])
    if u.get("return_type", "arithmetic") not in ("arithmetic", "geometric"):
        raise ValueError("universe.json: return_type must be 'arithmetic' or 'geometric'")
    return u


def tickers() -> list[str]:
    return [a["ticker"] for a in load_universe()["assets"]]


def asset_name(ticker: str) -> str:
    for a in load_universe()["assets"]:
        if a["ticker"] == ticker:
            return a["name"]
    return ticker


def assumption_return_type() -> str:
    return load_universe().get("return_type", "arithmetic")


def assumption_returns() -> pd.Series:
    """Long-run expected returns from universe.json as annual decimals."""
    return pd.Series({a["ticker"]: a["expected_return"] / 100 for a in load_universe()["assets"]})


@lru_cache(maxsize=1)
def load_prices() -> pd.DataFrame:
    df = pd.read_csv(PRICES_CSV, parse_dates=["date"], index_col="date").sort_index()
    missing = [t for t in tickers() if t not in df.columns]
    if missing:
        raise ValueError(f"prices.csv has no column for {missing}; re-run scripts/fetch_prices.py")
    df = df[tickers()]
    # Start once every fund trades (VEA is the late one, 26 Jul 2007) so all
    # estimates use the same rows for every asset. Forward-fill covers the odd
    # missing print; it shows up as a 0% day rather than a dropped row.
    first_full = df.dropna().index[0]
    return df.loc[first_full:].ffill()


@lru_cache(maxsize=1)
def daily_returns() -> pd.DataFrame:
    return load_prices().pct_change().dropna()


@lru_cache(maxsize=1)
def fingerprint() -> dict:
    """Enough to say exactly which data snapshot produced a report."""
    rets = daily_returns()
    return {
        "prices_sha256": hashlib.sha256(PRICES_CSV.read_bytes()).hexdigest(),
        "universe_sha256": hashlib.sha256(UNIVERSE_JSON.read_bytes()).hexdigest(),
        "first_date": str(rets.index[0].date()),
        "last_date": str(rets.index[-1].date()),
        "trading_days": int(len(rets)),
        "tickers": tickers(),
        "source": "Yahoo Finance daily adjusted closes via yfinance (backend/scripts/fetch_prices.py)",
        "assumption_source": load_universe()["assumption_source"],
    }
