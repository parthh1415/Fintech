import pandas as pd

from hedgewise.data import daily_returns, fingerprint, load_prices, load_universe, tickers


def test_universe_has_eleven_unique_funds():
    u = load_universe()
    assert len(u["assets"]) == 11
    assert len(set(tickers())) == 11
    assert all(0 < a["expected_return"] < 20 for a in u["assets"])


def test_prices_cover_every_fund_from_a_common_start():
    px = load_prices()
    assert list(px.columns) == tickers()
    assert not px.isna().any().any()
    assert px.index[0] >= pd.Timestamp("2007-07-26")  # VEA's first day
    assert px.index[0] <= pd.Timestamp("2007-08-31")
    assert px.index.is_monotonic_increasing


def test_returns_are_sane():
    r = daily_returns()
    assert len(r) > 4000
    # no single-day move over 40%; would mean a bad split adjustment
    assert r.abs().max().max() < 0.4


def test_fingerprint_is_stable():
    a, b = fingerprint(), fingerprint()
    assert a == b
    assert len(a["prices_sha256"]) == 64 and len(a["universe_sha256"]) == 64
