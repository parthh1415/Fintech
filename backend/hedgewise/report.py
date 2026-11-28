"""Reproducible decision report (owner: Parth).

Same inputs + same data snapshot + same engine version -> same report_id.
The report carries everything needed to rerun it: normalised inputs, every
assumption, the scenario grid, the model, and hashes of the data files.
"""
from __future__ import annotations

import hashlib
import json
import math
from datetime import datetime, timezone

import pandas as pd

from . import __version__
from .data import fingerprint
from .engine import ENGINE_SOURCE, SCENARIO_SHIFTS, Assumptions, audit
from .explain import explain, pct

MODEL = {
    "objective": "U(w) = w.mu - (gamma/2) * w' Sigma w  (mean-variance certainty equivalent, annual)",
    "net_benefit": "U(proposed) - U(current) - cost_bps/1e4 * turnover / horizon_years",
    "turnover": "sum of |w_proposed - w_current| (buys + sells)",
    "covariance": "sample covariance of daily returns in the estimation window, x252",
    "expected_returns": "historical mean x252, long-run assumptions from data/universe.json, or a blend of the two",
    "classification": "helps if net > band, hurts if net < -band, otherwise neutral",
    "scenario_grid": (f"every estimation window x focus-return shift {SCENARIO_SHIFTS} pp x "
                      "cost in {base, max(2*base, base+10bps)}"),
    "recommended_step": ("the fraction of the proposed change (0-100% in 5% steps) with the best 25th-percentile "
                         "net benefit across the grid; ties go to the smaller move; doing nothing scores 0"),
    "verdict_rules": {
        "HURTS": "base net benefit below -band",
        "NO_MEANINGFUL_BENEFIT": "base net benefit within +/-band",
        "ROBUST": "base helps and helps in >= 75% of scenarios",
        "FRAGILE": "base helps and helps in 40-75% of scenarios",
        "TOO_UNCERTAIN": "base helps but < 40% of scenarios do",
    },
}


UNITS = {
    "blend_weight": " (weight on history)",
    "risk_aversion": " (gamma)",
    "cost_bps": " bps per dollar traded",
    "horizon_years": " years",
    "return_shift": " percentage points on the focus fund",
    "neutral_band": "% a year",
}


def jsonable(obj):
    """pandas/numpy -> plain Python, and NaN/inf -> None so the JSON is valid."""
    if isinstance(obj, pd.Series):
        return {str(k): jsonable(v) for k, v in obj.items()}
    if isinstance(obj, dict):
        return {str(k): jsonable(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [jsonable(v) for v in obj]
    if hasattr(obj, "item") and not isinstance(obj, (str, bytes)):
        obj = obj.item()
    if isinstance(obj, float) and not math.isfinite(obj):
        return None
    return obj


def _id_weights(w: dict) -> dict:
    # Rounded to 6 dp for the hash only. Resubmitting the published weights
    # re-normalises them, which wiggles the last few bits; 6 dp absorbs that.
    out = {k: round(v, 6) for k, v in w.items()}
    return {k: v for k, v in out.items() if v > 0}


def report_id(inputs: dict, data_fp: dict) -> str:
    hashed = {**inputs, "current_weights": _id_weights(inputs["current_weights"]),
              "proposed_weights": _id_weights(inputs["proposed_weights"])}
    canonical = json.dumps({"inputs": hashed, "prices": data_fp["prices_sha256"],
                            "universe": data_fp["universe_sha256"], "engine": __version__,
                            "engine_source": ENGINE_SOURCE}, sort_keys=True)
    return hashlib.sha256(canonical.encode()).hexdigest()[:16]


def build_report(current: pd.Series, proposed: pd.Series, a: Assumptions, focus: str | None) -> dict:
    r = jsonable(audit(current, proposed, a, focus))
    fp = fingerprint()
    # full precision on purpose: these are what someone resubmits to rerun the report
    inputs = {
        "current_weights": {k: float(v) for k, v in current.items() if v > 0},
        "proposed_weights": {k: float(v) for k, v in proposed.items() if v > 0},
        "focus": r["focus"],
        "assumptions": r["assumptions"],
    }
    r["explanation"] = explain(r)
    r["reproducibility"] = {
        "report_id": report_id(inputs, fp),
        "engine_version": __version__,
        "engine_source": ENGINE_SOURCE,
        "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "inputs": inputs,
        "data": fp,
        "model": MODEL,
        "units": "All returns, volatilities and benefits are annual decimals (0.01 = 1% a year). Weights are fractions.",
        "disclaimer": ("Analytical estimates under the stated model and assumptions. Not a forecast and not "
                       "personal financial advice."),
    }
    return r


def to_markdown(r: dict) -> str:
    rep, a, p = r["reproducibility"], r["assumptions"], r["portfolios"]
    lines = [
        "# HEDGEWISE decision report",
        "",
        f"Report `{rep['report_id']}` · engine {rep['engine_version']} ({rep['engine_source']}) · generated {rep['generated_at']}",
        "",
        f"**Verdict: {r['verdict']['code'].replace('_', ' ').title()}.** {r['explanation']['summary']}",
        "",
        "## Findings",
    ]
    for f in r["explanation"]["findings"]:
        lines += ["", f"### {f['title']}", "", f["text"]]

    lines += ["", "## Portfolios", "", "| Fund | Current | Proposed | Recommended |", "|---|---:|---:|---:|"]
    funds = sorted(set(p["current"]["weights"]) | set(p["proposed"]["weights"]) | set(p["recommended"]["weights"]))
    for t in funds:
        lines.append(f"| {t} | {p['current']['weights'].get(t, 0):.1%} | {p['proposed']['weights'].get(t, 0):.1%} | "
                     f"{p['recommended']['weights'].get(t, 0):.1%} |")
    lines.append(f"| **Expected return** | {pct(p['current']['expected_return'])} | {pct(p['proposed']['expected_return'])} | "
                 f"{pct(p['recommended']['expected_return'])} |")
    lines.append(f"| **Volatility** | {pct(p['current']['volatility'])} | {pct(p['proposed']['volatility'])} | "
                 f"{pct(p['recommended']['volatility'])} |")

    lines += ["", "## Estimation windows", "", "| Window | Period | Net benefit / yr | Outcome |", "|---|---|---:|---|"]
    for w in r["windows"]:
        mark = " (base)" if w["is_base"] else ""
        lines.append(f"| {w['label']}{mark} | {w['start']} to {w['end']} | {pct(w['net_benefit'], signed=True)} | {w['outcome']} |")

    lines += ["", "## Trading costs", "", "| Cost (bps) | Net benefit / yr | Outcome |", "|---:|---:|---|"]
    for c in r["costs"]:
        mark = " (base)" if c["is_base"] else ""
        lines.append(f"| {c['cost_bps']:g}{mark} | {pct(c['net_benefit'], signed=True)} | {c['outcome']} |")

    lines += ["", "## Smaller adjustments", "",
              "| Share of change | Base net / yr | Helps in | 25th pct net / yr |", "|---:|---:|---:|---:|"]
    rec = r["action"]["alpha"]
    # every other row keeps the table short, but the recommended one always shows
    for i, s in enumerate(r["smaller_steps"]["rows"]):
        if i % 2 and s["alpha"] != rec:
            continue
        mark = " ← recommended" if s["alpha"] == rec else ""
        lines.append(f"| {s['alpha']:.0%}{mark} | {pct(s['base_net_benefit'], signed=True)} | {s['hit_rate']:.0%} | "
                     f"{pct(s['p25_net_benefit'], signed=True)} |")

    lines += ["", "## Assumptions", ""] + [f"- `{k}`: {v}{UNITS.get(k, '')}" for k, v in a.items()]
    lines += ["", "## Model", ""]
    for k, v in rep["model"].items():
        if isinstance(v, dict):
            lines.append(f"- `{k}`:")
            lines += [f"  - {kk}: {vv}" for kk, vv in v.items()]
        else:
            lines.append(f"- `{k}`: {v}")
    d = rep["data"]
    lines += ["", "## Data", "",
              f"- {d['source']}",
              f"- {d['first_date']} to {d['last_date']} ({d['trading_days']} trading days)",
              f"- prices.csv sha256 `{d['prices_sha256']}`",
              f"- universe.json sha256 `{d['universe_sha256']}`",
              f"- expected-return assumptions: {d['assumption_source']}",
              "", f"_{rep['disclaimer']}_", ""]
    return "\n".join(lines)
