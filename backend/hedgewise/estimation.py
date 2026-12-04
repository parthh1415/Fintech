"""Estimation windows, expected returns and covariance (owner: Sunny).

The estimation window is one of the assumptions we audit, so windows are
first-class objects with ids the frontend can show and the report can cite.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

from .data import TRADING_DAYS, assumption_return_type, assumption_returns, daily_returns

MIN_DAYS = 120  # below this an 11x11 covariance is mostly noise


@dataclass(frozen=True)
class Window:
    id: str
    label: str
    start: pd.Timestamp
    end: pd.Timestamp

    def describe(self) -> dict:
        return {"id": self.id, "label": self.label, "start": str(self.start.date()), "end": str(self.end.date())}


def windows(as_of: pd.Timestamp | None = None) -> list[Window]:
    """Every audit is tested against these. `as_of` builds the same set using
    only data up to that date, for the walk-forward validation."""
    rets = daily_returns()
    first = rets.index[0]
    end = rets.index[-1] if as_of is None else min(pd.Timestamp(as_of), rets.index[-1])

    def back(n):
        return end - pd.DateOffset(years=n)

    candidates = [
        Window("recent_3y", "Last 3 years", max(first, back(3)), end),
        Window("recent_5y", "Last 5 years", max(first, back(5)), end),
        Window("recent_10y", "Last 10 years", max(first, back(10)), end),
        Window("full", "Full history (since 2007, includes 2008 crisis)", first, end),
        Window("ex_recent_3y", "Everything except the last 3 years", first, back(3)),
        Window("early_2007_2015", "2007-2015 (crisis and recovery era)", first, min(end, pd.Timestamp("2015-12-31"))),
    ]
    # Early as_of dates clamp several windows onto the same span (in 2012,
    # "last 5y", "last 10y", "full" and "2007-2015" are all the same rows).
    # Keep the first of each span so no slice of history gets counted twice.
    out, spans = [], set()
    for w in candidates:
        if w.end <= w.start:
            continue
        rows = rets.loc[w.start:w.end]
        if len(rows) < MIN_DAYS:
            continue
        span = (rows.index[0], rows.index[-1])
        if span not in spans:
            out.append(w)
            spans.add(span)
    return out


def window_by_id(window_id: str, as_of: pd.Timestamp | None = None) -> Window:
    for w in windows(as_of):
        if w.id == window_id:
            return w
    raise KeyError(f"unknown or unavailable window '{window_id}'")


@dataclass
class Estimate:
    mu: pd.Series        # annual expected returns, decimals
    sigma: pd.DataFrame  # annual covariance
    mu_hist: pd.Series
    mu_assumed: pd.Series
    window: Window
    n_days: int


def covariance(returns: pd.DataFrame, frequency: str = "daily") -> pd.DataFrame:
    """Sample covariance, annualized; weekly/monthly are research-only options.

    Slice history before calling. Compound daily simple returns within each
    calendar bin, discard the first potentially partial bin and any bin whose
    closing label is later than the last observation. Never include future rows.
    """
    if frequency == "daily":
        return returns.cov() * TRADING_DAYS
    if frequency not in ("weekly", "monthly"):
        raise ValueError("covariance frequency must be daily, weekly, or monthly")
    rule, periods = ("W-FRI", 52) if frequency == "weekly" else ("ME", 12)
    if returns.empty:
        raise ValueError("empty covariance history")
    grouped = (1 + returns).resample(rule).prod(min_count=1) - 1
    grouped = grouped.iloc[1:]
    grouped = grouped.loc[grouped.index <= returns.index[-1]].dropna()
    if len(grouped) < 2:
        raise ValueError("insufficient completed periods for covariance")
    return grouped.cov() * periods


def estimate(window: Window, mu_mode: str = "blend", blend_weight: float = 0.5,
             *, covariance_frequency: str = "daily") -> Estimate:
    """mu_mode:
    historical  - arithmetic mean daily return over the window x 252
    assumptions - long-run numbers from universe.json
    blend       - blend_weight * historical + (1 - blend_weight) * assumptions
    """
    rets = daily_returns().loc[window.start:window.end]
    mu_hist = rets.mean() * TRADING_DAYS  # arithmetic, which is what mean-variance wants
    sigma = covariance(rets, covariance_frequency)
    mu_assumed = assumption_returns().reindex(rets.columns)
    if assumption_return_type() == "geometric":
        # published CMAs usually quote compound returns; mixing those with an
        # arithmetic history mean would understate every fund by ~variance/2
        mu_assumed = mu_assumed + np.diag(sigma.values) / 2

    if mu_mode == "historical":
        mu = mu_hist
    elif mu_mode == "assumptions":
        mu = mu_assumed
    elif mu_mode == "blend":
        b = float(np.clip(blend_weight, 0.0, 1.0))
        mu = b * mu_hist + (1 - b) * mu_assumed
    else:
        raise ValueError(f"unknown mu_mode '{mu_mode}'")

    # tiny ridge so a short window can never hand us a singular matrix
    sigma = sigma + np.eye(len(sigma)) * 1e-8
    return Estimate(mu=mu.copy(), sigma=sigma, mu_hist=mu_hist, mu_assumed=mu_assumed, window=window, n_days=len(rets))
