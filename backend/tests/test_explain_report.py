"""The explanation must only say what the numbers say. These are the
grounding tests: if anyone (or an LLM layer) changes the wording, the
numbers quoted still have to match the report."""
import json
import re

import pytest

from hedgewise.engine import Assumptions, apply_change, normalize
from hedgewise.explain import bps, duration, join, pct
from hedgewise.report import build_report, jsonable, to_markdown

CASES = [
    ({"SPY": 8000, "XLK": 4000, "VEA": 2000, "AGG": 5000, "GLD": 1000}, ("XLK", 40), {}),
    ({"SPY": 8000, "XLK": 4000, "VEA": 2000, "AGG": 5000, "GLD": 1000}, ("XLK", 40), {"return_shift": 6, "risk_aversion": 1}),
    ({"SPY": 6000, "XLK": 3000, "AGG": 1000}, ("AGG", 40), {}),
    ({"SPY": 5000, "XLK": 5000}, ("XLK", 10), {"cost_bps": 200}),
    ({"SPY": 4000, "IWM": 2000, "VWO": 2000, "TLT": 2000}, ("GLD", 15), {"mu_mode": "historical", "window": "full"}),
]


@pytest.fixture(params=CASES, ids=lambda c: f"{c[1][0]}->{c[1][1]}%{c[2]}")
def report(request):
    current, change, kw = request.param
    cur = normalize(current, "c")
    prop = apply_change(cur, *change)
    return build_report(cur, prop, Assumptions(**kw), None)


def test_base_case_numbers_match(report):
    text = report["explanation"]["findings"][0]["text"]
    b = report["base"]
    for key in ("delta_expected_return", "delta_volatility", "net_benefit"):
        assert pct(b[key], signed=True) in text, key
    assert pct(b["cost_drag"], 3) in text


def test_needs_numbers_match(report):
    text = report["explanation"]["findings"][1]["text"]
    th = report["thresholds"]
    if th["return_breakeven"]:
        assert pct(th["return_breakeven"]["required_focus_return"], 1) in text
        assert pct(th["return_breakeven"]["assumed_focus_return"], 1) in text
    if th["cost_breakeven_bps"] is not None:
        assert bps(th["cost_breakeven_bps"]) in text
    ra = th["risk_aversion_breakeven"]
    if ra and ra["status"] == "threshold":
        assert f"{ra['value']:.1f}" in text


def test_window_counts_match(report):
    text = report["explanation"]["findings"][2]["text"]
    ws = report["windows"]
    for name, outcome in (("helps", "helps"), ("hurts", "hurts"), ("makes little difference", "neutral")):
        k = sum(w["outcome"] == outcome for w in ws)
        if k == len(ws):
            assert f"{name} in all {k}" in text
        elif k:
            assert f"{name} in {k}" in text
        else:
            assert f"{name} in" not in text


def test_robustness_rates_match(report):
    text = report["explanation"]["findings"][3]["text"]
    v = report["verdict"]
    assert f"helps in {v['hit_rate']:.0%}" in text and f"hurts in {v['hurt_rate']:.0%}" in text


def test_summary_agrees_with_action(report):
    s = report["explanation"]["summary"]
    kind = report["action"]["kind"]
    assert report["verdict"]["headline"] in s
    expect = {"keep_current": "keeping your current allocation", "smaller_change": "smaller move",
              "proposed_change": "the full change holds up"}[kind]
    assert expect in s.lower()
    if kind == "smaller_change":
        assert f"{report['action']['alpha']:.0%} of the proposed change" in s


def test_no_unrendered_template_bits(report):
    blob = report["explanation"]["summary"] + " ".join(f["text"] for f in report["explanation"]["findings"])
    assert "{" not in blob and "}" not in blob and "-0.00%" not in blob
    assert not re.search(r"\b(nan|inf|none)\b", blob, re.IGNORECASE)


def test_report_is_valid_json_and_reproducible(report):
    json.dumps(report, allow_nan=False)
    inp = report["reproducibility"]["inputs"]
    cur = normalize(inp["current_weights"], "c")
    prop = normalize(inp["proposed_weights"], "p")
    again = build_report(cur, prop, Assumptions(**inp["assumptions"]), inp["focus"])
    assert again["reproducibility"]["report_id"] == report["reproducibility"]["report_id"]
    assert again["base"]["net_benefit"] == pytest.approx(report["base"]["net_benefit"], abs=1e-12)


def test_report_id_changes_with_inputs(pair):
    cur, prop = pair
    a = build_report(cur, prop, Assumptions(), None)["reproducibility"]["report_id"]
    b = build_report(cur, prop, Assumptions(cost_bps=11), None)["reproducibility"]["report_id"]
    assert a != b and re.fullmatch(r"[0-9a-f]{16}", a)


def test_markdown_contains_everything(report):
    md = to_markdown(report)
    assert report["reproducibility"]["report_id"] in md
    assert report["reproducibility"]["data"]["prices_sha256"] in md
    for f in report["explanation"]["findings"]:
        assert f["text"] in md


def test_report_id_round_trips_from_published_inputs():
    """Regression: resubmitting reproducibility.inputs gave a different id
    for about 1 in 5 random portfolios because of rounding before normalising."""
    import numpy as np
    rng = np.random.default_rng(3)
    names = ["SPY", "XLK", "IWM", "XLV", "VEA", "VWO", "VNQ", "GLD", "AGG", "TLT", "SHY"]
    for _ in range(25):
        pick = rng.choice(names, size=rng.integers(2, 6), replace=False)
        cur = normalize({t: float(rng.uniform(1, 1000)) for t in pick}, "c")
        target = str(rng.choice(names))
        try:
            prop = apply_change(cur, target, float(rng.uniform(5, 60)))
            r1 = build_report(cur, prop, Assumptions(), None)
        except ValueError:
            continue
        inp = r1["reproducibility"]["inputs"]
        r2 = build_report(normalize(inp["current_weights"], "c"), normalize(inp["proposed_weights"], "p"),
                          Assumptions(**inp["assumptions"]), inp["focus"])
        assert r1["reproducibility"]["report_id"] == r2["reproducibility"]["report_id"]


def test_markdown_always_shows_the_recommended_row(pair):
    cur, prop = pair
    r = build_report(cur, prop, Assumptions(return_shift=6, risk_aversion=1), None)
    md = to_markdown(r)
    assert f"| {r['action']['alpha']:.0%} ← recommended |" in md


def test_formatting_helpers():
    assert bps(0.04) == "under 0.1 bps" and bps(4.25) == "4.2 bps" and bps(281.4) == "281 bps"
    assert duration(0.01) == "less than a month" and duration(0.5) == "6 months" and duration(2.25) == "2.2 years"
    assert join(["a"]) == "a" and join(["a", "b"]) == "a and b" and join(["a, x", "b", "c"]) == "a, x; b; and c"
    assert pct(-0.00001, 2, signed=True) == "+0.00%"


def test_jsonable_scrubs_nan():
    import numpy as np
    assert jsonable({"a": float("nan"), "b": [np.float64(np.inf), np.int64(3)]}) == {"a": None, "b": [None, 3]}
