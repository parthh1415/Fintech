"""Download daily adjusted closes for the fund universe into data/prices.csv.

The CSV is committed so every audit is reproducible offline. Re-run this only
when you deliberately want fresher data, then commit the new file. Reports
record a hash of the CSV, so old reports stay traceable to their data.

    cd backend && .venv/bin/python scripts/fetch_prices.py
"""
import json
import sys
from pathlib import Path

import yfinance as yf

ROOT = Path(__file__).resolve().parents[1]
UNIVERSE = json.loads((ROOT / "data" / "universe.json").read_text())
OUT = ROOT / "data" / "prices.csv"


def main() -> None:
    tickers = [a["ticker"] for a in UNIVERSE["assets"]]
    df = yf.download(tickers, start="2007-01-01", auto_adjust=True, progress=False)["Close"]
    df = df[tickers].dropna(how="all").round(6)
    if df.empty:
        sys.exit("got no data back - check your connection or upgrade yfinance")
    missing = [t for t in tickers if df[t].dropna().empty]
    if missing:
        sys.exit(f"no prices for {missing}")
    df.index.name = "date"
    df.to_csv(OUT, date_format="%Y-%m-%d")
    for t in tickers:
        print(f"{t}: first {df[t].first_valid_index().date()}", file=sys.stderr)
    print(f"wrote {OUT} ({len(df)} rows)", file=sys.stderr)


if __name__ == "__main__":
    main()
