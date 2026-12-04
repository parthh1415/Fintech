"""Walk-forward validation (owner: Sunny): does auditing
recommendations help on history the audit never saw?

At each rebalance date only data from *before* that date is used. Three
strategies start from the user's current portfolio:

  do_nothing  buy and hold, never trade
  follow      trade to whatever the recommender says, every time
  audited     apply the HEDGEWISE step rule and only move as far as it survives

The recommender is a deliberately naive, disclosed stand-in for an
investing tool: long-only mean-variance on trailing historical returns.
We can't reproduce any real product's logic, so we test against this one.

Stability alone isn't success (never trading is perfectly stable), so
return, risk, drawdown, turnover and costs are reported side by side.
"""
from __future__ import annotations

import numpy as np
import pandas as pd
from scipy.optimize import minimize

from .data import TRADING_DAYS, daily_returns
from .estimation import covariance, estimate, windows
# Keep the available objective until Aha's promoted module is merged.
from .standin.objective import Assumptions, compare

VALIDATION_ALPHAS = [round(x, 1) for x in np.linspace(0, 1, 11)]
SHIFTS = [-2, 0, 2]
# The live audit always tests six distinct slices of history. Early on, most
# of them collapse onto the same few years the recommender just optimised on,
# so an "audit" would only be re-checking the optimiser against its own data
# (in 2010 that waved through a 60% gold move). Until the full set exists the
# audited strategy holds still. Found in review on 28 Nov; disclosed in notes.
MIN_AUDIT_WINDOWS = 6


def optimize(mu: pd.Series, sigma: pd.DataFrame, gamma: float, max_weight: float) -> pd.Series:
    n = len(mu)
    if n == 0 or not np.isfinite(gamma) or gamma <= 0 or not 0 < max_weight <= 1:
        raise ValueError("invalid optimizer inputs")
    sigma = sigma.reindex(index=mu.index, columns=mu.index)
    m, s = mu.values, sigma.values
    if not np.isfinite(m).all() or not np.isfinite(s).all():
        raise ValueError("non-finite optimizer inputs")
    cap = max(max_weight, 1 / n)  # a cap below 1/n has no feasible solution

    res = minimize(lambda w: -(w @ m - 0.5 * gamma * w @ s @ w), np.full(n, 1 / n),
                   jac=lambda w: -(m - gamma * s @ w), method="SLSQP",
                   bounds=[(0, cap)] * n, constraints=[{"type": "eq", "fun": lambda w: w.sum() - 1}],
                   options={"maxiter": 300, "ftol": 1e-12})
    # A failed solve is not an investment recommendation. ValueError follows
    # the API's existing validation error handling and aborts this simulation.
    w = np.asarray(res.x, dtype=float)
    tolerance = 1e-7
    if (not res.success or w.shape != (n,) or not np.isfinite(w).all()
            or abs(w.sum() - 1.0) > tolerance
            or (w < -tolerance).any() or (w > cap + tolerance).any()):
        raise ValueError(f"Portfolio optimization failed or returned invalid weights: {res.message}")
    w = np.clip(w, 0, None)
    w /= w.sum()
    if (w > cap + tolerance).any():
        raise ValueError("Portfolio optimization exceeded the allocation limit after normalization")
    return pd.Series(w, index=mu.index)


def audited_alpha(w0: pd.Series, w1: pd.Series, a: Assumptions, as_of: pd.Timestamp,
                  min_windows: int = MIN_AUDIT_WINDOWS, *, covariance_frequency: str = "daily") -> float:
    """Same rule as audit.smaller_steps (best 25th percentile, ties to the
    smaller move) on a coarser grid, using only data up to as_of."""
    delta = w1 - w0
    if delta.abs().max() < 1e-6:
        return 0.0
    if len(windows(as_of)) < min_windows:
        return 0.0
    focus = str(delta.idxmax())
    # History only: the long-run assumptions in universe.json were written
    # in 2026, so blending them into a 2012 decision would be look-ahead.
    ests = [estimate(w, "historical", covariance_frequency=covariance_frequency) for w in windows(as_of)]
    if not ests:
        return 0.0
    hi_cost = max(2 * a.cost_bps, a.cost_bps + 10)
    band = a.neutral_band / 100
    best_alpha, best_p25 = 0.0, band  # a move has to clear the band, same as the live audit
    for alpha in VALIDATION_ALPHAS[1:]:
        wa = w0 + alpha * delta
        nets = [compare(w0, wa, e.mu, e.sigma, a.with_(return_shift=a.return_shift + s, cost_bps=c), focus)["net_benefit"]
                for e in ests for s in SHIFTS for c in (a.cost_bps, hi_cost)]
        p25 = float(np.percentile(nets, 25))
        if p25 > best_p25 + 1e-9:
            best_alpha, best_p25 = alpha, p25
    return best_alpha


def _metrics(values: pd.Series, turnovers: list[float], costs: list[float], targets: list[pd.Series]) -> dict:
    rets = values.pct_change().dropna()
    years = len(rets) / TRADING_DAYS
    cagr = float(values.iloc[-1] / values.iloc[0]) ** (1 / years) - 1 if years > 0 else 0.0
    vol = float(rets.std() * np.sqrt(TRADING_DAYS))
    instability = (float(np.mean([(targets[i] - targets[i - 1]).abs().sum() for i in range(1, len(targets))]))
                   if len(targets) > 1 else 0.0)
    return {
        "cagr": cagr,
        "volatility": vol,
        "return_per_risk": cagr / vol if vol > 0 else None,
        "max_drawdown": float((values / values.cummax() - 1).min()),
        "total_turnover": float(sum(turnovers)),
        "total_cost": float(sum(costs)),
        "trades": int(sum(1 for t in turnovers if t > 1e-6)),
        "allocation_instability": instability,
        "final_value": float(values.iloc[-1]),
    }


def walk_forward(start_weights: pd.Series, a: Assumptions, lookback_years: int = 3,
                 rebalance_months: int = 12, max_weight: float = 0.6,
                 min_audit_windows: int = MIN_AUDIT_WINDOWS, *,
                 covariance_frequency: str = "daily", decision_observer=None) -> dict:
    if any(isinstance(x, bool) or not isinstance(x, int) or x <= 0
           for x in (lookback_years, rebalance_months, min_audit_windows)):
        raise ValueError("lookback, rebalance interval, and minimum windows must be positive integers")
    if min_audit_windows > 6:
        raise ValueError("minimum audit windows cannot exceed six")
    if covariance_frequency not in ("daily", "weekly", "monthly"):
        raise ValueError("invalid covariance frequency")
    rets = daily_returns()
    start_weights = start_weights.reindex(rets.columns).fillna(0.0)
    first = rets.index[0] + pd.DateOffset(years=lookback_years)
    if first >= rets.index[-1]:
        raise ValueError("lookback is longer than the available history")

    planned, d = [], first
    while d <= rets.index[-1]:
        planned.append(d)
        d = d + pd.DateOffset(months=rebalance_months)
    # snap each planned date to the first trading day on or after it
    reb_dates = sorted({rets.index[rets.index.searchsorted(p)] for p in planned})
    reb_set = set(reb_dates)

    names = ["do_nothing", "follow", "audited"]
    w = {k: start_weights.copy() for k in names}
    value = {k: 1.0 for k in names}
    curve = {k: [] for k in names}
    turns = {k: [] for k in names}
    costs = {k: [] for k in names}
    targets = {k: [] for k in names}
    decisions = []

    sim = rets.loc[reb_dates[0]:]
    for day, r in sim.iterrows():
        if day in reb_set:
            # strictly before today: today's return is what we're about to earn
            hist = rets.loc[day - pd.DateOffset(years=lookback_years):day].iloc[:-1]
            rec = optimize(hist.mean() * TRADING_DAYS, covariance(hist, covariance_frequency), a.risk_aversion, max_weight)
            as_of = hist.index[-1]
            n_windows = len(windows(as_of))
            alpha = audited_alpha(w["audited"], rec, a, as_of, min_audit_windows, covariance_frequency=covariance_frequency)
            new = {"do_nothing": w["do_nothing"], "follow": rec, "audited": w["audited"] + alpha * (rec - w["audited"])}
            if decision_observer is not None:
                decision_observer(day, as_of, {k: v.copy() for k, v in w.items()},
                                  rec.copy(), alpha, {k: v.copy() for k, v in new.items()})
            for k in names:
                to = float((new[k] - w[k]).abs().sum())
                c = a.cost_bps / 1e4 * to
                value[k] *= 1 - c
                turns[k].append(to)
                costs[k].append(c)
                if k != "do_nothing":  # drift isn't a decision, so it doesn't count as instability
                    targets[k].append(new[k].copy())
                w[k] = new[k].copy()
            decisions.append({"date": str(day.date()), "data_through": str(as_of.date()),
                              "recommended": {t: float(v) for t, v in rec.items() if v > 1e-4},
                              "audited_alpha": alpha, "audit_windows": n_windows,
                              "audit_active": n_windows >= min_audit_windows})
        for k in names:
            pr = float(w[k] @ r)
            value[k] *= 1 + pr
            w[k] = w[k] * (1 + r) / (1 + pr)  # weights drift with prices between rebalances
            curve[k].append(value[k])

    out = {}
    start_stamp = sim.index[0] - pd.Timedelta(days=1)
    for k in names:
        series = pd.Series([1.0] + curve[k], index=[start_stamp] + list(sim.index))
        out[k] = _metrics(series, turns[k], costs[k], targets[k])
        # month-end points for the chart, but pinned to real dates: start at 1.0 on
        # the first day and label the last point with the last trading day, not 30 Nov
        monthly = series.iloc[1:].resample("ME").last()
        pts = [{"date": str(sim.index[0].date()), "value": 1.0}]
        pts += [{"date": str(min(i, sim.index[-1]).date()), "value": float(v)} for i, v in monthly.items()]
        out[k]["curve"] = pts

    return {
        "period": {"start": str(sim.index[0].date()), "end": str(sim.index[-1].date())},
        "rebalances": len(reb_dates),
        "audit_active_from": next((d["date"] for d in decisions if d["audit_active"]), None),
        "strategies": out,
        "decisions": decisions,
        "recommender": (f"Long-only mean-variance optimiser on trailing {lookback_years}-year historical returns, "
                        f"risk aversion {a.risk_aversion:g}, max {max_weight:.0%} per fund, rebalanced every "
                        f"{rebalance_months} months. A disclosed stand-in for an investing tool, not any real product."),
        "notes": [
            "Costs are charged on every trade at the assumed bps rate; taxes are not modelled.",
            "Each decision only uses price data from before its rebalance date.",
            ("The audited step rule uses historical returns only in this test: the long-run assumptions were "
             "written in 2026, so using them for past decisions would leak the future."),
            (f"The audited strategy only trades once all {min_audit_windows} distinct history windows exist "
             "(before that, most windows are the same years the recommender optimised on, so the check would be "
             "circular). Until then it holds its starting portfolio."),
            "Historical audit uses 10% trade steps and return shifts -2, 0, +2 pp; live audit uses 5% steps and -2, -1, 0, +1, +2 pp.",
            f"Covariance frequency: {covariance_frequency}; expected returns always use daily arithmetic means times 252.",
            "A stable strategy can still perform badly; read return, risk and drawdown together.",
        ],
    }
