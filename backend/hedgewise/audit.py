"""Stress-test a proposed portfolio change against keeping the current allocation.

Tests, in the order the report shows them:
  1. base case            does the change beat doing nothing?
  2. estimation window    does the answer survive a different slice of history?
  3. return assumptions   how far can the focus asset's return move before it flips?
  4. trading costs        does the benefit survive costs?
  5. smaller adjustments  does a partial move get most of the benefit?
Then a verdict and a recommended action, both from fixed, documented rules.
"""
from __future__ import annotations

from functools import lru_cache

import numpy as np
import pandas as pd

from .data import load_universe, tickers
from .objective import HELPS, HURTS, NEUTRAL, Assumptions, classify, compare, turnover
from .standin.estimation import Estimate, estimate, window_by_id, windows

ALPHAS = [round(x, 2) for x in np.linspace(0, 1, 21)]
RETURN_SHIFT_CURVE = [round(x, 2) for x in np.arange(-5, 5.01, 0.25)]
COST_CURVE = [0, 5, 10, 25, 50, 100, 200]
SCENARIO_SHIFTS = [-2, -1, 0, 1, 2]
EPS = 1e-9
MIN_FOCUS_CHANGE = 1e-6


class AuditInputError(ValueError):
    pass


# ------------------------------------------------------------ portfolio inputs

def normalize(holdings: dict[str, float], label: str) -> pd.Series:
    """Dollar amounts or weights in, weights summing to 1 out."""
    universe = tickers()
    unknown = [t for t in holdings if t not in universe]
    if unknown:
        raise AuditInputError(f"{label}: {unknown} not in the fund universe ({', '.join(universe)})")
    values = list(holdings.values())
    if any(not np.isfinite(v) for v in values):
        raise AuditInputError(f"{label}: holdings must be finite numbers")
    if any(v < 0 for v in values):
        raise AuditInputError(f"{label}: negative holdings aren't supported (long-only)")
    w = pd.Series(holdings, dtype=float).reindex(universe).fillna(0.0)
    if w.max() <= 0:
        raise AuditInputError(f"{label}: holdings add up to zero")
    w = w / w.max()  # scale first so 1e308 + 1e308 can't overflow to inf
    return w / w.sum()


def apply_change(current: pd.Series, ticker: str, target_weight_pct: float) -> pd.Series:
    """'Raise XLK to 40%' -> a full proposed portfolio. Every other fund is
    scaled by the same factor so the total stays at 100%."""
    if ticker not in current.index:
        raise AuditInputError(f"{ticker} not in the fund universe")
    t = target_weight_pct / 100
    if not 0 <= t <= 1:
        raise AuditInputError("target weight must be between 0 and 100%")
    others = current.drop(ticker)
    other_weight = others.sum()
    if other_weight == 0 and t < 1:
        raise AuditInputError(f"current portfolio is 100% {ticker}; there's nothing to move the rest into")
    proposed = others / other_weight * (1 - t) if other_weight > 0 else others
    proposed[ticker] = t
    return proposed.reindex(current.index)


def pick_focus(current: pd.Series, proposed: pd.Series, focus: str | None) -> str:
    delta = proposed - current
    if delta.abs().max() < MIN_FOCUS_CHANGE:
        raise AuditInputError("the proposed portfolio is the same as the current one")
    if focus:
        if focus not in current.index:
            raise AuditInputError(f"focus {focus} not in the fund universe")
        if abs(delta[focus]) < MIN_FOCUS_CHANGE:
            # stress-testing a fund the change doesn't touch would make every return test a no-op
            raise AuditInputError(f"focus {focus}'s weight doesn't change in this proposal; pick a fund that moves")
        return focus
    return str(delta.idxmax())


# ------------------------------------------------------------ helpers

@lru_cache(maxsize=256)
def _cached_estimate(window_id: str, mu_mode: str, blend_weight: float) -> Estimate:
    return estimate(window_by_id(window_id), mu_mode, blend_weight)


def est_for(a: Assumptions) -> Estimate:
    return _cached_estimate(a.window, a.mu_mode, round(float(a.blend_weight), 6))


def run(w0: pd.Series, w1: pd.Series, a: Assumptions, focus: str) -> dict:
    e = est_for(a)
    return compare(w0, w1, e.mu, e.sigma, a, focus)


def _stress_net_benefits(
    w0: pd.Series, w1: pd.Series, a: Assumptions, focus: str,
    points: list[Assumptions], alphas: np.ndarray,
) -> np.ndarray:
    """Evaluate the same trade at each step (row) and assumption point (column)."""
    delta = w1 - w0
    focus_change = float(delta[focus])
    full_turnover = turnover(w0, w1)
    projections = {}
    for window in dict.fromkeys(point.window for point in points):
        e = est_for(a.with_(window=window))
        covariance = e.sigma @ delta
        projections[window] = (
            float(delta @ e.mu_hist), float(delta @ e.mu_assumed),
            float(w0 @ covariance), float(delta @ covariance),
        )
    historical, assumed, cross_variance, trade_variance = np.array(
        [projections[point.window] for point in points]
    ).T

    if a.mu_mode == "historical":
        expected_gain = historical
    elif a.mu_mode == "assumptions":
        expected_gain = assumed
    else:  # round as est_for does for a point evaluation
        blend = np.clip([round(float(point.blend_weight), 6) for point in points], 0, 1)
        expected_gain = blend * historical + (1 - blend) * assumed

    expected_gain = expected_gain + focus_change * np.array([point.return_shift / 100 for point in points])
    risk_aversion = np.array([point.risk_aversion for point in points])
    cost_drag = full_turnover * np.array([point.cost_bps / 1e4 / point.horizon_years for point in points])

    # At w0 + alpha*delta, variance changes by 2*alpha*w0'Σdelta + alpha²*delta'Σdelta.
    # Expected return and costs scale linearly, so each scenario is one quadratic.
    linear = expected_gain - risk_aversion * cross_variance - cost_drag
    quadratic = 0.5 * risk_aversion * trade_variance
    nets = alphas[:, None] * (linear - alphas[:, None] * quadratic)

    # The labelled boundaries are strict. Use the point scorer when rounding
    # in the two equivalent formulae could put a value on different sides.
    band = a.neutral_band / 100
    near_band = (alphas[:, None] != 0) & (np.abs(np.abs(nets) - band) <= 1e-12)
    for row, col in np.argwhere(near_band):
        weight = w1 if alphas[row] == 1 else w0 + alphas[row] * delta
        nets[row, col] = run(w0, weight, points[col], focus)["net_benefit"]
    return nets


def _concentration(w: pd.Series) -> dict:
    hhi = float((w ** 2).sum())
    groups: dict[str, float] = {}
    for asset in load_universe()["assets"]:
        groups[asset["group"]] = groups.get(asset["group"], 0.0) + float(w[asset["ticker"]])
    return {
        "largest_holding": str(w.idxmax()),
        "largest_weight": float(w.max()),
        "effective_holdings": 1 / hhi if hhi > 0 else 0.0,
        "group_weights": {k: v for k, v in groups.items() if v > EPS},
    }


def portfolio_summary(w: pd.Series, a: Assumptions, focus: str) -> dict:
    e = est_for(a)
    mu = e.mu.copy()
    mu[focus] += a.return_shift / 100
    er = float(w @ mu)
    var = float(w @ e.sigma @ w)
    return {
        "weights": {k: float(v) for k, v in w.items() if v > EPS},
        "expected_return": er,
        "volatility": float(np.sqrt(max(var, 0.0))),
        "risk_adjusted_return": er - 0.5 * a.risk_aversion * var,
        **_concentration(w),
    }


# ------------------------------------------------------------ "what needs to be true"

def thresholds(w0: pd.Series, w1: pd.Series, a: Assumptions, focus: str) -> dict:
    """Where the net benefit crosses zero along one assumption, holding the
    others at the base case. All closed form; tests plug them back in."""
    r = run(w0, w1, a, focus)
    net, gross = r["net_benefit"], r["gross_benefit"]
    d_focus = float(w1[focus] - w0[focus])
    to = r["turnover"]
    out: dict = {"focus": focus, "focus_weight_change": d_focus}

    # net is linear in the focus return with slope = its weight change
    if abs(d_focus) >= MIN_FOCUS_CHANGE:
        shift = -net / d_focus
        # Break-even is net = 0, but the outcome label only says "helps" once
        # net clears the neutral band. Give the UI both so the slider can show
        # the neutral zone in between instead of looking broken.
        band = a.neutral_band / 100
        shift_help = (band - net) / d_focus
        out["return_breakeven"] = {
            "required_focus_return": r["focus_expected_return"] + shift,
            "required_focus_return_to_help": r["focus_expected_return"] + shift_help,
            "assumed_focus_return": r["focus_expected_return"],
            "shift_to_breakeven": shift,
            "shift_to_help": shift_help,
            # adding to the focus asset: it has to beat the bar. Cutting it: stay under it.
            "direction": "above" if d_focus > 0 else "below",
        }
    else:
        out["return_breakeven"] = None

    # net is linear in cost; once gross <= 0 no cost level rescues it
    out["cost_breakeven_bps"] = gross * a.horizon_years / to * 1e4 if (to > EPS and gross > 0) else None

    # net = d_er - gamma/2 * d_var - cost_drag, solved for gamma
    d_var = r["proposed"]["variance"] - r["current"]["variance"]
    d_er = r["delta_expected_return"]
    if abs(d_var) > 1e-12:
        g_star = 2 * (d_er - r["cost_drag"]) / d_var
        helps_when = "below" if d_var > 0 else "above"
        if g_star <= 0:
            # no positive risk aversion sits on the far side of the line
            status = "never" if helps_when == "below" else "always"
        else:
            status = "threshold"
        out["risk_aversion_breakeven"] = {"value": g_star, "helps_when": helps_when, "status": status}
    else:
        out["risk_aversion_breakeven"] = None

    out["min_horizon_years"] = r["one_off_cost"] / gross if (gross > 0 and r["one_off_cost"] > 0) else None
    out["gross_benefit"] = gross
    return out


# ------------------------------------------------------------ the tests

def window_test(w0, w1, a: Assumptions, focus: str) -> list[dict]:
    rows = []
    for w in windows():
        aw = a.with_(window=w.id)
        r = run(w0, w1, aw, focus)
        e = est_for(aw)
        rows.append({
            **w.describe(),
            "is_base": w.id == a.window,
            "net_benefit": r["net_benefit"],
            "delta_expected_return": r["delta_expected_return"],
            "delta_volatility": r["delta_volatility"],
            "outcome": r["outcome"],
            "focus_historical_return": float(e.mu_hist[focus]),
            "focus_expected_return": r["focus_expected_return"],
        })
    return rows


def return_curve(w0, w1, a: Assumptions, focus: str) -> list[dict]:
    rows = []
    for s in RETURN_SHIFT_CURVE:
        shift = round(a.return_shift + s, 4)
        r = run(w0, w1, a.with_(return_shift=shift), focus)
        rows.append({"shift": shift, "focus_expected_return": r["focus_expected_return"],
                     "net_benefit": r["net_benefit"], "outcome": r["outcome"]})
    return rows


def cost_test(w0, w1, a: Assumptions, focus: str) -> list[dict]:
    rows = []
    for c in sorted(set(COST_CURVE + [a.cost_bps])):
        r = run(w0, w1, a.with_(cost_bps=c), focus)
        rows.append({"cost_bps": c, "is_base": c == a.cost_bps, "one_off_cost": r["one_off_cost"],
                     "net_benefit": r["net_benefit"], "outcome": r["outcome"]})
    return rows


def scenario_grid(a: Assumptions) -> list[Assumptions]:
    """Every combination the robustness numbers use. Disclosed in the report
    so 'robust' never means something we can't show."""
    hi_cost = max(2 * a.cost_bps, a.cost_bps + 10)
    return [a.with_(window=w.id, return_shift=a.return_shift + s, cost_bps=c)
            for w in windows() for s in SCENARIO_SHIFTS for c in (a.cost_bps, hi_cost)]


def smaller_steps(w0, w1, a: Assumptions, focus: str) -> dict:
    grid = scenario_grid(a)
    band = a.neutral_band / 100
    full_base = run(w0, w1, a, focus)["net_benefit"]
    scenario_nets = _stress_net_benefits(w0, w1, a, focus, grid, np.array(ALPHAS))
    rows = []
    delta = w1 - w0
    for alpha, nets in zip(ALPHAS, scenario_nets):
        wa = w1 if alpha == 1 else w0 + alpha * delta
        base = full_base if alpha == 1 else run(w0, wa, a, focus)["net_benefit"]
        rows.append({
            "alpha": alpha,
            "weights": {k: float(v) for k, v in wa.items() if v > EPS},
            "base_net_benefit": base,
            "share_of_full_benefit": base / full_base if full_base > 1e-12 else None,
            "turnover": turnover(w0, wa),
            "largest_weight": float(wa.max()),
            "hit_rate": float((nets > band).mean()) if alpha > 0 else 0.0,
            "hurt_rate": float((nets < -band).mean()) if alpha > 0 else 0.0,
            "p25_net_benefit": float(np.percentile(nets, 25)),
            "median_net_benefit": float(np.median(nets)),
            "worst_net_benefit": float(nets.min()),
        })

    # Recommended step: the best 25th-percentile outcome across the grid.
    # It only counts if that 25th percentile clears the neutral band, i.e. the
    # move actually helps (not just "barely positive") in at least three
    # quarters of the tested worlds. Otherwise doing nothing wins. Ties go to
    # the smaller move.
    best = max(rows, key=lambda r: (round(r["p25_net_benefit"], 9), -r["alpha"]))
    if best["p25_net_benefit"] <= band:
        best = rows[0]

    similar = next((r for r in rows if r["alpha"] > 0 and r["share_of_full_benefit"] is not None
                    and r["share_of_full_benefit"] >= 0.8), None)
    return {
        "rows": rows,
        "recommended_alpha": best["alpha"],
        "smallest_alpha_for_80pct": similar["alpha"] if similar else None,
        "scenario_count": len(grid),
    }


# ------------------------------------------------------------ verdict

VERDICTS = {
    "ROBUST": "Holds up: the change helps in most of the tested assumptions.",
    "FRAGILE": "Fragile: the change helps in the base case but flips under several reasonable assumptions.",
    "TOO_UNCERTAIN": "Too uncertain: the base case looks good, but most tested assumptions don't support it.",
    "NO_MEANINGFUL_BENEFIT": "No meaningful benefit: under your own assumptions it barely differs from doing nothing.",
    "HURTS": "Not supported: under your own assumptions the change is worse than doing nothing.",
}


def verdict(base_net: float, full_row: dict, band: float) -> str:
    if base_net < -band:
        return "HURTS"
    if base_net <= band:
        return "NO_MEANINGFUL_BENEFIT"
    if full_row["hit_rate"] >= 0.75:
        return "ROBUST"
    if full_row["hit_rate"] >= 0.40:
        return "FRAGILE"
    return "TOO_UNCERTAIN"


def action(steps: dict) -> dict:
    alpha = steps["recommended_alpha"]
    kind = "keep_current" if alpha == 0 else "proposed_change" if alpha >= 1 else "smaller_change"
    row = next(r for r in steps["rows"] if r["alpha"] == alpha)
    return {"kind": kind, "alpha": alpha, "weights": row["weights"], "row": row}


def audit(current: pd.Series, proposed: pd.Series, a: Assumptions, focus: str | None = None) -> dict:
    window_by_id(a.window)  # fail early on a bad window id
    focus = pick_focus(current, proposed, focus)
    base = run(current, proposed, a, focus)
    steps = smaller_steps(current, proposed, a, focus)
    full_row = steps["rows"][-1]
    v = verdict(base["net_benefit"], full_row, a.neutral_band / 100)
    act = action(steps)
    recommended = current + act["alpha"] * (proposed - current)
    return {
        "focus": focus,
        "assumptions": a.as_dict(),
        "base": base,
        "portfolios": {
            "current": portfolio_summary(current, a, focus),
            "proposed": portfolio_summary(proposed, a, focus),
            "recommended": portfolio_summary(recommended, a, focus),
        },
        "thresholds": thresholds(current, proposed, a, focus),
        "windows": window_test(current, proposed, a, focus),
        "return_curve": return_curve(current, proposed, a, focus),
        "costs": cost_test(current, proposed, a, focus),
        "smaller_steps": steps,
        "verdict": {"code": v, "headline": VERDICTS[v], "hit_rate": full_row["hit_rate"], "hurt_rate": full_row["hurt_rate"]},
        "action": act,
    }


# ------------------------------------------------------------ assumption map

MAP_AXES = {
    "return_shift": {"label": "Focus asset return shift (pp)", "default": [round(x, 2) for x in np.arange(-5, 5.01, 0.5)],
                     "min": -20, "max": 20},
    "cost_bps": {"label": "Trading cost (bps)", "default": [0, 10, 25, 50, 75, 100, 150, 200], "min": 0, "max": 1000},
    "risk_aversion": {"label": "Risk aversion (gamma)", "default": [1, 2, 3, 4, 5, 6, 8, 10], "min": 0.01, "max": 50},
    "horizon_years": {"label": "Holding horizon (years)", "default": [0.5, 1, 2, 3, 5, 7, 10], "min": 0.25, "max": 30},
    "blend_weight": {"label": "Weight on history vs long-run assumptions", "default": [0, 0.25, 0.5, 0.75, 1], "min": 0, "max": 1},
    "window": {"label": "Estimation window", "default": None},
}


def _axis_values(axis: str, given) -> list:
    if not given:
        return [w.id for w in windows()] if axis == "window" else list(MAP_AXES[axis]["default"])
    if axis == "window":
        valid = {w.id for w in windows()}
        bad = [v for v in given if v not in valid]
        if bad:
            raise AuditInputError(f"unknown window ids {bad}")
        return list(given)
    if any(isinstance(v, bool) for v in given):
        raise AuditInputError(f"{axis} values must be numbers")
    try:
        vals = [float(v) for v in given]
    except (TypeError, ValueError):
        raise AuditInputError(f"{axis} values must be numbers")
    if any(not np.isfinite(v) for v in vals):
        raise AuditInputError(f"{axis} values must be finite")
    lo, hi = MAP_AXES[axis]["min"], MAP_AXES[axis]["max"]
    if any(not lo <= v <= hi for v in vals):
        raise AuditInputError(f"{axis} values must be between {lo} and {hi}")
    return vals


def assumption_map(current, proposed, a: Assumptions, focus: str | None, x_axis: str, y_axis: str,
                   x_values=None, y_values=None) -> dict:
    if x_axis not in MAP_AXES or y_axis not in MAP_AXES or x_axis == y_axis:
        raise AuditInputError(f"axes must be two different values from {list(MAP_AXES)}")
    window_by_id(a.window)
    focus = pick_focus(current, proposed, focus)
    xs, ys = _axis_values(x_axis, x_values), _axis_values(y_axis, y_values)
    if len(xs) * len(ys) > 2500:
        raise AuditInputError("map too large (max 2500 cells)")
    notes = []
    base_overrides = {}
    if "blend_weight" in (x_axis, y_axis) and a.mu_mode != "blend":
        # "historical" is the same as blend weight 1 and "assumptions" is weight 0,
        # so the base point lands where the user's real setting is
        base_overrides["blend_weight"] = 1.0 if a.mu_mode == "historical" else 0.0
        notes.append(f"mu_mode '{a.mu_mode}' is shown as blend weight {base_overrides['blend_weight']:g} on this map")
        a = a.with_(mu_mode="blend", blend_weight=base_overrides["blend_weight"])
    points = [a.with_(**{x_axis: x, y_axis: y}) for y in ys for x in xs]
    unique_points = list(dict.fromkeys(points))
    values = _stress_net_benefits(current, proposed, a, focus, unique_points, np.array([1.0]))[0]
    by_point = dict(zip(unique_points, values))
    z = np.array([by_point[point] for point in points]).reshape(len(ys), len(xs)).tolist()
    band = a.neutral_band / 100
    outcome = [[classify(net, band) for net in row] for row in z]
    return {
        "focus": focus,
        "x": {"axis": x_axis, "label": MAP_AXES[x_axis]["label"], "values": xs},
        "y": {"axis": y_axis, "label": MAP_AXES[y_axis]["label"], "values": ys},
        "net_benefit": z,
        "outcome": outcome,
        "base_point": {"x": getattr(a, x_axis), "y": getattr(a, y_axis)},
        "counts": {k: sum(row.count(k) for row in outcome) for k in (HELPS, NEUTRAL, HURTS)},
        "model": "Mean-variance certainty equivalent, net of trading costs spread over the holding horizon",
        "assumptions": a.as_dict(),
        "notes": notes,
    }
