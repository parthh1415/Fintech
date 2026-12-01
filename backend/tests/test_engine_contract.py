"""Check the engine contract by plugging in thresholds and testing against brute force."""
from itertools import combinations

import numpy as np
import pandas as pd
import pytest

from hedgewise.data import daily_returns
from hedgewise.engine import (SCENARIO_SHIFTS, AuditInputError, Assumptions, apply_change, assumption_map,
                              audit, normalize, pick_focus, run, thresholds, walk_forward, windows)
from hedgewise.explain import explain

FOCUS = "XLK"


# ---------------------------------------------------------------- inputs

def test_normalize_and_change(pair):
    cur, prop = pair
    assert cur.sum() == pytest.approx(1) and prop.sum() == pytest.approx(1)
    assert cur["XLK"] == pytest.approx(0.2) and prop["XLK"] == pytest.approx(0.4)
    assert prop["SPY"] / cur["SPY"] == pytest.approx(prop["AGG"] / cur["AGG"])


def test_bad_inputs_raise():
    with pytest.raises(AuditInputError):
        normalize({"NOPE": 1}, "x")
    with pytest.raises(AuditInputError):
        normalize({"SPY": -1, "AGG": 2}, "x")
    with pytest.raises(AuditInputError):
        normalize({"SPY": 0}, "x")
    with pytest.raises(AuditInputError):
        apply_change(normalize({"XLK": 1}, "x"), "XLK", 50)
    with pytest.raises(AuditInputError):
        apply_change(normalize({"XLK": 1, "SPY": 1}, "x"), "XLK", 120)
    cur = normalize({"SPY": 1, "AGG": 1}, "c")
    with pytest.raises(AuditInputError):
        pick_focus(cur, cur.copy(), None)


def test_focus_defaults_to_biggest_increase(pair):
    cur, prop = pair
    assert pick_focus(cur, prop, None) == "XLK"
    assert pick_focus(cur, prop, "AGG") == "AGG"


def test_focus_defaults_to_larger_of_two_increases():
    cur = normalize({"SPY": 70, "XLK": 15, "AGG": 15}, "current")
    prop = normalize({"SPY": 40, "XLK": 35, "AGG": 25}, "proposed")
    result = audit(cur, prop, Assumptions())
    other_focus = audit(cur, prop, Assumptions(), "AGG")
    assert result["focus"] == "XLK"
    assert result["thresholds"]["focus_weight_change"] == pytest.approx(0.20)
    assert other_focus["thresholds"]["focus_weight_change"] == pytest.approx(0.10)
    assert result["base"]["net_benefit"] == other_focus["base"]["net_benefit"]
    assert "Its break-even: XLK needs" in explain(result)["summary"]
    assert "Its break-even: AGG needs" in explain(other_focus)["summary"]


def test_change_from_single_holding():
    cur = normalize({"SPY": 1}, "current")
    prop = apply_change(cur, "AGG", 30)
    assert prop.sum() == pytest.approx(1)
    assert prop["SPY"] == pytest.approx(0.70)
    assert prop["AGG"] == pytest.approx(0.30)
    assert apply_change(cur, "AGG", 100)["AGG"] == 1
    with pytest.raises(AuditInputError, match="nothing to move the rest into"):
        apply_change(cur, "SPY", 70)


def test_change_preserves_a_small_existing_holding():
    cur = normalize({"SPY": 1, "AGG": 1e-10}, "current")
    prop = apply_change(cur, "SPY", 70)
    assert prop["SPY"] == pytest.approx(0.70)
    assert prop["AGG"] == pytest.approx(0.30)


def test_unchanged_focus_has_no_return_threshold(pair):
    cur, prop = pair
    with pytest.raises(AuditInputError, match="doesn't change"):
        pick_focus(cur, prop, "TLT")
    assert thresholds(cur, prop, Assumptions(), "TLT")["return_breakeven"] is None


# ---------------------------------------------------------------- objective

def test_net_benefit_by_hand(pair):
    """Recompute the base case from scratch with numpy, independent of the engine."""
    cur, prop = pair
    a = Assumptions()
    r = run(cur, prop, a, FOCUS)
    w = next(x for x in windows() if x.id == a.window)
    rets = daily_returns().loc[w.start:w.end]
    mu = 0.5 * rets.mean() * 252 + 0.5 * pd.Series({"SPY": .065, "XLK": .07, "IWM": .07, "XLV": .065, "VEA": .07,
                                                     "VWO": .075, "VNQ": .065, "GLD": .035, "AGG": .045,
                                                     "TLT": .045, "SHY": .038})
    sig = rets.cov().values * 252
    u = lambda x: x @ mu.values - 1.5 * x @ sig @ x  # noqa: E731
    cost = 10 / 1e4 * np.abs(prop.values - cur.values).sum() / 3
    assert r["net_benefit"] == pytest.approx(u(prop.values) - u(cur.values) - cost, abs=1e-7)


def test_costs_only_ever_hurt(pair):
    cur, prop = pair
    nets = [run(cur, prop, Assumptions(cost_bps=c), FOCUS)["net_benefit"] for c in (0, 10, 50, 200)]
    assert nets == sorted(nets, reverse=True)


# ---------------------------------------------------------------- break-evens

@pytest.mark.parametrize("change", [("XLK", 40), ("XLK", 5), ("AGG", 60), ("GLD", 30)])
def test_return_breakeven_plugs_back_to_zero(change):
    cur = normalize({"SPY": 8000, "XLK": 4000, "VEA": 2000, "AGG": 5000, "GLD": 1000}, "c")
    prop = apply_change(cur, *change)
    a = Assumptions()
    focus = pick_focus(cur, prop, None)
    rb = thresholds(cur, prop, a, focus)["return_breakeven"]
    at = run(cur, prop, a.with_(return_shift=rb["shift_to_breakeven"] * 100), focus)
    assert at["net_benefit"] == pytest.approx(0, abs=1e-10)
    # and the direction is right: a bit past the line in the stated direction helps
    nudge = 0.5 if rb["direction"] == "above" else -0.5
    past = run(cur, prop, a.with_(return_shift=rb["shift_to_breakeven"] * 100 + nudge), focus)
    assert past["net_benefit"] > 0


@pytest.mark.parametrize("change", [("XLK", 40), ("XLK", 5)])
def test_help_threshold_is_where_the_label_flips(change):
    """The slider shows two marks: break-even (net 0) and where the label
    turns 'helps' (net = band). Check the second one lands exactly."""
    cur = normalize({"SPY": 8000, "XLK": 4000, "VEA": 2000, "AGG": 5000, "GLD": 1000}, "c")
    prop = apply_change(cur, *change)
    a = Assumptions()
    rb = thresholds(cur, prop, a, "XLK")["return_breakeven"]
    at = run(cur, prop, a.with_(return_shift=rb["shift_to_help"] * 100), "XLK")
    assert at["net_benefit"] == pytest.approx(a.neutral_band / 100, abs=1e-10)
    step = 0.05 if rb["direction"] == "above" else -0.05
    assert run(cur, prop, a.with_(return_shift=rb["shift_to_help"] * 100 + step), "XLK")["outcome"] == "helps"
    assert run(cur, prop, a.with_(return_shift=rb["shift_to_help"] * 100 - step), "XLK")["outcome"] == "neutral"


def test_return_breakeven_when_focus_is_cut():
    cur = normalize({"SPY": 8000, "XLK": 4000, "VEA": 2000, "AGG": 5000, "GLD": 1000}, "c")
    prop = apply_change(cur, "XLK", 5)
    a = Assumptions()
    rb = thresholds(cur, prop, a, "XLK")["return_breakeven"]
    assert rb["direction"] == "below"
    at = run(cur, prop, a.with_(return_shift=rb["shift_to_breakeven"] * 100), "XLK")
    assert at["net_benefit"] == pytest.approx(0, abs=1e-12)
    past = run(cur, prop, a.with_(return_shift=rb["shift_to_breakeven"] * 100 - 0.5), "XLK")
    assert past["net_benefit"] > 0
    above = run(cur, prop, a.with_(return_shift=rb["shift_to_breakeven"] * 100 + 0.5), "XLK")
    assert above["net_benefit"] < 0


def test_risk_aversion_breakeven(pair):
    cur, prop = pair
    a = Assumptions()
    ra = thresholds(cur, prop, a, FOCUS)["risk_aversion_breakeven"]
    assert ra["status"] == "threshold"
    assert run(cur, prop, a.with_(risk_aversion=ra["value"]), FOCUS)["net_benefit"] == pytest.approx(0, abs=1e-10)
    side = ra["value"] * (0.8 if ra["helps_when"] == "below" else 1.2)
    assert run(cur, prop, a.with_(risk_aversion=side), FOCUS)["net_benefit"] > 0


def test_risk_aversion_threshold_when_variance_falls():
    cur = normalize({"SPY": 1}, "current")
    prop = apply_change(cur, "AGG", 100)
    a = Assumptions()
    r = run(cur, prop, a, "AGG")
    ra = thresholds(cur, prop, a, "AGG")["risk_aversion_breakeven"]
    assert r["proposed"]["variance"] < r["current"]["variance"]
    assert ra["status"] == "threshold"
    assert ra["helps_when"] == "above"
    gamma = ra["value"]
    assert run(cur, prop, a.with_(risk_aversion=gamma - 1), "AGG")["net_benefit"] < 0
    assert run(cur, prop, a.with_(risk_aversion=gamma), "AGG")["net_benefit"] == pytest.approx(0, abs=1e-12)
    assert run(cur, prop, a.with_(risk_aversion=gamma + 1), "AGG")["net_benefit"] > 0


def test_cost_and_horizon_breakevens(pair):
    cur, prop = pair
    a = Assumptions(return_shift=4)  # make the gross benefit positive
    th = thresholds(cur, prop, a, FOCUS)
    assert th["cost_breakeven_bps"] is not None
    assert run(cur, prop, a.with_(cost_bps=th["cost_breakeven_bps"]), FOCUS)["net_benefit"] == pytest.approx(0, abs=1e-10)
    h = th["min_horizon_years"]
    assert run(cur, prop, a.with_(horizon_years=h), FOCUS)["net_benefit"] == pytest.approx(0, abs=1e-10)


def test_no_cost_breakeven_when_gross_is_negative(pair):
    cur, prop = pair
    th = thresholds(cur, prop, Assumptions(return_shift=-5), FOCUS)
    assert th["gross_benefit"] < 0 and th["cost_breakeven_bps"] is None and th["min_horizon_years"] is None


# ---------------------------------------------------------------- audit + rules

def test_audit_rules_hold(pair):
    cur, prop = pair
    r = audit(cur, prop, Assumptions())
    rows = r["smaller_steps"]["rows"]
    assert [x["alpha"] for x in rows] == [round(i * 0.05, 2) for i in range(21)]
    assert rows[0]["p25_net_benefit"] == 0
    chosen = next(x for x in rows if x["alpha"] == r["action"]["alpha"])
    best = max(x["p25_net_benefit"] for x in rows)
    if best > 0.001:
        assert chosen["p25_net_benefit"] == pytest.approx(best)
    else:
        assert r["action"]["alpha"] == 0
    assert r["smaller_steps"]["scenario_count"] == len(windows()) * 5 * 2
    # verdict agrees with the base case
    band = 0.001
    code = r["verdict"]["code"]
    net = r["base"]["net_benefit"]
    if net < -band:
        assert code == "HURTS"
    elif net <= band:
        assert code == "NO_MEANINGFUL_BENEFIT"
    else:
        assert code in {"ROBUST", "FRAGILE", "TOO_UNCERTAIN"}


@pytest.mark.parametrize("risk_aversion", [0.1, 50])
@pytest.mark.parametrize("cost_bps", [0, 1000])
def test_steps_match_brute_force_at_assumption_extremes(pair, risk_aversion, cost_bps):
    cur, prop = pair
    a = Assumptions(risk_aversion=risk_aversion, cost_bps=cost_bps)
    result = audit(cur, prop, a)
    base = result["base"]
    assert base["utility_proposed"] == pytest.approx(
        base["proposed"]["expected_return"] - risk_aversion * base["proposed"]["variance"] / 2
    )
    assert base["cost_drag"] == pytest.approx((cost_bps / 1e4) * 0.4 / a.horizon_years)
    stress_cost = max(cost_bps * 2, cost_bps + 10)
    grid = [a.with_(window=w.id, return_shift=s, cost_bps=c)
            for w in windows() for s in SCENARIO_SHIFTS for c in (cost_bps, stress_cost)]
    assert result["smaller_steps"]["scenario_count"] == len(grid) == 60
    p25_by_alpha = {}
    for row in result["smaller_steps"]["rows"]:
        alpha = row["alpha"]
        weights = cur + alpha * (prop - cur)
        points = [run(cur, weights, g, FOCUS) for g in grid]
        nets = [p["net_benefit"] for p in points]
        p25_by_alpha[alpha] = float(np.percentile(nets, 25))
        assert row["turnover"] == pytest.approx(0.4 * alpha)
        assert row["base_net_benefit"] == pytest.approx(run(cur, weights, a, FOCUS)["net_benefit"], abs=1e-12)
        assert row["p25_net_benefit"] == pytest.approx(p25_by_alpha[alpha], abs=1e-12)
        assert row["median_net_benefit"] == pytest.approx(np.median(nets), abs=1e-12)
        assert row["worst_net_benefit"] == pytest.approx(min(nets), abs=1e-12)
        assert row["hit_rate"] == sum(p["outcome"] == "helps" for p in points) / len(grid)
        assert row["hurt_rate"] == sum(p["outcome"] == "hurts" for p in points) / len(grid)
    best = max(p25_by_alpha, key=lambda alpha: (round(p25_by_alpha[alpha], 9), -alpha))
    assert result["action"]["alpha"] == (best if p25_by_alpha[best] > a.neutral_band / 100 else 0)


def test_hurtful_full_change_can_overshoot_a_helpful_smaller_step():
    cur = normalize({"SHY": 1}, "current")
    prop = apply_change(cur, FOCUS, 100)
    a = Assumptions()
    result = audit(cur, prop, a)
    assert result["verdict"]["code"] == "HURTS"
    assert result["action"]["kind"] == "smaller_change"
    assert result["action"]["row"]["p25_net_benefit"] > a.neutral_band / 100
    assert result["action"]["row"]["hit_rate"] >= 0.75
    summary = explain(result)["summary"]
    assert "The full change overshoots" in summary
    assert f"{result['action']['alpha']:.0%} of the proposed change" in summary


def test_recommended_move_must_clear_the_band():
    """Regression: a move whose 25th percentile was positive but inside the
    neutral band used to be recommended with a 38% hit rate."""
    cur = normalize({"XLK": .182, "GLD": .239, "TLT": .365, "SHY": .215}, "c")
    prop = normalize({"SPY": .077, "VWO": .175, "TLT": .417, "SHY": .330}, "p")
    r = audit(cur, prop, Assumptions(risk_aversion=10, cost_bps=0))
    act = r["action"]
    if act["alpha"] > 0:
        assert act["row"]["p25_net_benefit"] > 0.001
        assert act["row"]["hit_rate"] >= 0.75


@pytest.mark.parametrize("seed", range(15))
def test_any_recommended_move_wins_three_quarters(seed):
    rng = np.random.default_rng(seed)
    names = list(normalize({"SPY": 1}, "x").index)
    cur = normalize({t: float(v) for t, v in zip(names, rng.dirichlet(np.ones(11) * 0.5))}, "c")
    prop = normalize({t: float(v) for t, v in zip(names, rng.dirichlet(np.ones(11) * 0.5))}, "p")
    r = audit(cur, prop, Assumptions(risk_aversion=float(rng.choice([1, 3, 10])), cost_bps=float(rng.choice([0, 10, 50]))))
    if r["action"]["alpha"] > 0:
        assert r["action"]["row"]["hit_rate"] >= 0.75


def test_past_windows_have_no_duplicate_spans():
    for as_of in ("2010-07-26", "2012-07-27", "2014-07-28", "2016-07-27", "2026-11-27"):
        ws = windows(pd.Timestamp(as_of))
        spans = [(w.start, w.end) for w in ws]
        assert len(spans) == len(set(spans)), as_of
    assert len(windows()) == 6  # today all six are distinct


def test_tailwind_flips_to_helping(pair):
    cur, prop = pair
    r = audit(cur, prop, Assumptions(return_shift=6, risk_aversion=1))
    assert r["base"]["outcome"] == "helps"
    assert r["verdict"]["code"] in {"ROBUST", "FRAGILE", "TOO_UNCERTAIN"}


def test_windows_never_inverted():
    for w in windows():
        assert w.start < w.end
    for as_of in ("2011-01-03", "2014-06-30", "2020-03-16"):
        for w in windows(pd.Timestamp(as_of)):
            assert w.end <= pd.Timestamp(as_of)


def test_map_matches_point_evaluations(pair):
    cur, prop = pair
    a = Assumptions()
    m = assumption_map(cur, prop, a, None, "return_shift", "cost_bps", [-2, 0, 2], [0, 50])
    for j, y in enumerate(m["y"]["values"]):
        for i, x in enumerate(m["x"]["values"]):
            expect = run(cur, prop, a.with_(return_shift=x, cost_bps=y), FOCUS)["net_benefit"]
            assert m["net_benefit"][j][i] == pytest.approx(expect)
    assert sum(m["counts"].values()) == 6


AXIS_SAMPLES = {
    "return_shift": [-20, 0.13, 20],
    "cost_bps": [0, 1000],
    "risk_aversion": [0.1, 50],
    "horizon_years": [0.25, 30],
    "blend_weight": [0, 0.123456789, 1],
    "window": ["recent_5y", "full"],
}


@pytest.mark.parametrize("x_axis,y_axis", combinations(AXIS_SAMPLES, 2))
def test_all_map_axis_pairs_match_point_evaluations(pair, x_axis, y_axis):
    cur, _ = pair
    prop = apply_change(cur, FOCUS, 5)  # negative focus exposure
    a = Assumptions(mu_mode="historical")
    xs, ys = AXIS_SAMPLES[x_axis], AXIS_SAMPLES[y_axis]
    m = assumption_map(cur, prop, a, FOCUS, x_axis, y_axis, xs, ys)
    if "blend_weight" in (x_axis, y_axis):
        a = a.with_(mu_mode="blend", blend_weight=1)
    assert m["base_point"] == {"x": getattr(a, x_axis), "y": getattr(a, y_axis)}
    for j, y in enumerate(ys):
        for i, x in enumerate(xs):
            expect = run(cur, prop, a.with_(**{x_axis: x, y_axis: y}), FOCUS)
            assert m["net_benefit"][j][i] == pytest.approx(expect["net_benefit"], abs=1e-12)
            assert m["outcome"][j][i] == expect["outcome"]


def test_map_preserves_point_labels_at_neutral_boundaries(pair):
    cur, prop = pair
    a = Assumptions(mu_mode="assumptions")
    th = thresholds(cur, prop, a, FOCUS)
    rb = th["return_breakeven"]
    break_even = rb["shift_to_breakeven"] * 100
    upper_edge = rb["shift_to_help"] * 100
    lower_edge = 2 * break_even - upper_edge
    xs = [lower_edge, upper_edge, lower_edge]
    m = assumption_map(cur, prop, a, FOCUS, "return_shift", "cost_bps", xs, [a.cost_bps])
    expected = [run(cur, prop, a.with_(return_shift=x), FOCUS) for x in xs]
    assert m["net_benefit"][0] == [p["net_benefit"] for p in expected]
    assert m["outcome"][0] == [p["outcome"] for p in expected]


def test_map_rejects_bad_axes(pair):
    cur, prop = pair
    with pytest.raises(AuditInputError):
        assumption_map(cur, prop, Assumptions(), None, "cost_bps", "cost_bps")
    with pytest.raises(AuditInputError):
        assumption_map(cur, prop, Assumptions(), None, "horizon_years", "cost_bps", [0], None)
    with pytest.raises(AuditInputError):
        assumption_map(cur, prop, Assumptions(), None, "window", "cost_bps", ["nope"], None)


# ---------------------------------------------------------------- validation

def test_geometric_assumptions_get_converted(monkeypatch):
    from hedgewise.standin import estimation as est_mod
    w = windows()[1]
    arith = est_mod.estimate(w, "assumptions")
    monkeypatch.setattr(est_mod, "assumption_return_type", lambda: "geometric")
    geo = est_mod.estimate(w, "assumptions")
    expect = arith.mu + np.diag(arith.sigma.values) / 2
    assert np.allclose(geo.mu.values, expect.values, atol=1e-7)
    assert (geo.mu > arith.mu).all()


def test_walk_forward_audit_waits_for_full_window_set(pair):
    """Regression: in 2010 the only window was the recommender's own lookback,
    so the 'audit' approved a 60% gold move by checking the optimiser against itself."""
    cur, _ = pair
    v = walk_forward(cur, Assumptions())
    assert v["audit_active_from"] is not None
    for d in v["decisions"]:
        if not d["audit_active"]:
            assert d["audited_alpha"] == 0
            assert d["audit_windows"] < 6
    assert any("distinct history windows" in n for n in v["notes"])


def test_walk_forward_shape_and_no_lookahead(pair):
    cur, _ = pair
    v = walk_forward(cur, Assumptions())
    assert set(v["strategies"]) == {"do_nothing", "follow", "audited"}
    dn = v["strategies"]["do_nothing"]
    assert dn["total_turnover"] == 0 and dn["allocation_instability"] == 0 and dn["trades"] == 0
    for d in v["decisions"]:
        assert d["data_through"] < d["date"]
        assert sum(d["recommended"].values()) == pytest.approx(1, abs=1e-3)
        assert 0 <= d["audited_alpha"] <= 1
    # follow trades at least as much as audited, by construction of the step rule
    assert v["strategies"]["follow"]["total_turnover"] >= v["strategies"]["audited"]["total_turnover"] - 1e-9


def test_walk_forward_curve_starts_at_one_and_ends_on_last_trading_day(pair):
    cur, _ = pair
    v = walk_forward(cur, Assumptions())
    for s in v["strategies"].values():
        assert s["curve"][0] == {"date": v["period"]["start"], "value": 1.0}
        assert s["curve"][-1]["date"] == v["period"]["end"]
        assert s["curve"][-1]["value"] == pytest.approx(s["final_value"])
