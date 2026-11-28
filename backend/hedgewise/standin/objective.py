"""The single objective every change is judged by, plus the cost model
(stand-in for Aha's slice).

    U(w) = w.mu - (gamma / 2) * w' Sigma w        risk-adjusted return, % a year
    net  = U(proposed) - U(current) - cost_bps/1e4 * turnover / horizon_years

Picked because it's standard, explainable in a sentence, and every threshold
we show has a closed form, so the numbers on screen can be checked by hand.
"""
from __future__ import annotations

from dataclasses import dataclass, replace

import numpy as np
import pandas as pd

HELPS, NEUTRAL, HURTS = "helps", "neutral", "hurts"


@dataclass(frozen=True)
class Assumptions:
    mu_mode: str = "blend"          # historical | assumptions | blend
    blend_weight: float = 0.5       # weight on history when mu_mode == blend
    window: str = "recent_5y"
    risk_aversion: float = 3.0      # gamma
    cost_bps: float = 10.0          # cost per dollar traded, basis points
    horizon_years: float = 3.0      # one-off costs are spread over this
    return_shift: float = 0.0       # percentage points added to the focus asset's expected return
    neutral_band: float = 0.10      # % a year; anything smaller counts as "makes little difference"

    def with_(self, **kw) -> "Assumptions":
        return replace(self, **kw)

    def as_dict(self) -> dict:
        return dict(self.__dict__)


def portfolio_stats(w: pd.Series, mu: pd.Series, sigma: pd.DataFrame) -> dict:
    er = float(w @ mu)
    var = float(w @ sigma @ w)
    return {"expected_return": er, "volatility": float(np.sqrt(max(var, 0.0))), "variance": var}


def turnover(w0: pd.Series, w1: pd.Series) -> float:
    """Fraction of the portfolio traded, buys plus sells. Moving 10% from one
    fund to another is 0.20 turnover."""
    return float((w1 - w0).abs().sum())


def classify(net: float, band: float) -> str:
    if net > band:
        return HELPS
    if net < -band:
        return HURTS
    return NEUTRAL


def compare(w0: pd.Series, w1: pd.Series, mu: pd.Series, sigma: pd.DataFrame, a: Assumptions, focus: str) -> dict:
    """Score moving from w0 to w1 under one fixed set of assumptions.
    Rates come back as annual decimals; the frontend formats them."""
    mu = mu.copy()
    mu[focus] += a.return_shift / 100
    s0 = portfolio_stats(w0, mu, sigma)
    s1 = portfolio_stats(w1, mu, sigma)
    g = a.risk_aversion
    u0 = s0["expected_return"] - 0.5 * g * s0["variance"]
    u1 = s1["expected_return"] - 0.5 * g * s1["variance"]
    to = turnover(w0, w1)
    one_off_cost = a.cost_bps / 1e4 * to
    cost_drag = one_off_cost / a.horizon_years
    gross = u1 - u0
    net = gross - cost_drag
    return {
        "current": s0,
        "proposed": s1,
        "utility_current": u0,
        "utility_proposed": u1,
        "delta_expected_return": s1["expected_return"] - s0["expected_return"],
        "delta_volatility": s1["volatility"] - s0["volatility"],
        "delta_risk_penalty": -0.5 * g * (s1["variance"] - s0["variance"]),
        "gross_benefit": gross,
        "turnover": to,
        "one_off_cost": one_off_cost,
        "cost_drag": cost_drag,
        "net_benefit": net,
        "outcome": classify(net, a.neutral_band / 100),
        "focus_expected_return": float(mu[focus]),
    }
