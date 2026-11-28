from fastapi.testclient import TestClient

from hedgewise.api import app

c = TestClient(app)
BODY = {"current": {"SPY": 8000, "XLK": 4000, "VEA": 2000, "AGG": 5000, "GLD": 1000},
        "change": {"ticker": "XLK", "target_weight": 40}}


def test_health_and_universe():
    assert c.get("/api/health").json()["ok"] is True
    u = c.get("/api/universe").json()
    assert len(u["assets"]) == 11
    assert u["defaults"]["window"] == "recent_5y"
    assert {w["id"] for w in u["windows"]} >= {"recent_3y", "recent_5y", "full"}
    assert u["demo"]["change"]["ticker"] == "XLK"


def test_audit_matches_contract_fields():
    j = c.post("/api/audit", json=BODY).json()
    assert {"focus", "assumptions", "base", "portfolios", "thresholds", "windows", "return_curve", "costs",
            "smaller_steps", "verdict", "action", "explanation", "reproducibility"} <= j.keys()
    assert {f["id"] for f in j["explanation"]["findings"]} == {
        "base_case", "what_needs_to_be_true", "windows", "robustness", "smaller_change", "limits"}
    assert j["action"]["kind"] in {"keep_current", "smaller_change", "proposed_change"}


def test_evaluate_matches_audit_base():
    a = c.post("/api/audit", json=BODY).json()
    e = c.post("/api/evaluate", json=BODY).json()
    assert abs(a["base"]["net_benefit"] - e["result"]["net_benefit"]) < 1e-12


def test_proposed_weights_equivalent_to_change():
    a = c.post("/api/evaluate", json=BODY).json()
    prop = {"SPY": 30, "XLK": 40, "VEA": 7.5, "AGG": 18.75, "GLD": 3.75}
    b = c.post("/api/evaluate", json={"current": BODY["current"], "proposed": prop}).json()
    assert abs(a["result"]["net_benefit"] - b["result"]["net_benefit"]) < 1e-12


def test_map_and_window_axis():
    m = c.post("/api/map", json=BODY).json()
    assert len(m["net_benefit"]) == len(m["y"]["values"]) and len(m["net_benefit"][0]) == len(m["x"]["values"])
    m2 = c.post("/api/map", json={**BODY, "x_axis": "window", "y_axis": "risk_aversion"}).json()
    assert m2["x"]["values"][0] == "recent_3y"


def test_markdown():
    md = c.post("/api/report.md", json=BODY)
    assert md.status_code == 200 and md.text.startswith("# HEDGEWISE decision report")


def test_errors_are_readable_422s():
    cases = [
        {"current": BODY["current"]},                                  # no proposal
        {**BODY, "proposed": {"SPY": 1}},                              # both proposal kinds
        {**BODY, "current": {"FOO": 1}},                               # unknown ticker
        {**BODY, "assumptions": {"window": "nope"}},                   # bad window
        {**BODY, "assumptions": {"risk_aversion": 0}},                 # out of range
        {**BODY, "change": {"ticker": "XLK", "target_weight": 20}},   # same as current
    ]
    for body in cases:
        r = c.post("/api/audit", json=body)
        assert r.status_code == 422, body
        assert r.json()["detail"]
    assert c.post("/api/map", json={**BODY, "x_axis": "cost_bps", "y_axis": "cost_bps"}).status_code == 422
    assert c.post("/api/report.md", json={**BODY, "current": {"FOO": 1}}).status_code == 422


def test_nan_and_infinity_are_422_not_500():
    raw = [
        '{"current":{"SPY":1,"XLK":1},"change":{"ticker":"XLK","target_weight":40},"assumptions":{"cost_bps":NaN}}',
        '{"current":{"SPY":1,"XLK":1},"change":{"ticker":"XLK","target_weight":NaN}}',
        '{"current":{"SPY":1,"XLK":1},"change":{"ticker":"XLK","target_weight":1e400}}',
        '{"current":{"SPY":NaN,"XLK":1},"change":{"ticker":"XLK","target_weight":40}}',
        '{"current":{"SPY":1,"XLK":1},"change":{"ticker":"XLK","target_weight":40},"assumptions":{"return_shift":Infinity}}',
    ]
    for path in ("/api/audit", "/api/evaluate", "/api/map", "/api/report.md"):
        for body in raw:
            r = c.post(path, content=body, headers={"content-type": "application/json"})
            assert r.status_code == 422, (path, body, r.text)
    r = c.post("/api/validate", content='{"current":{"SPY":1},"max_weight":NaN}',
               headers={"content-type": "application/json"})
    assert r.status_code == 422


def test_unknown_fields_are_rejected():
    assert c.post("/api/audit", json={**BODY, "assumptions": {"cost": 500}}).status_code == 422
    assert c.post("/api/audit", json={**BODY, "assumption": {}}).status_code == 422


def test_focus_defaults_to_the_changed_fund():
    """Regression: 'set SPY to 20%' used to stress-test AGG."""
    j = c.post("/api/evaluate", json={**BODY, "change": {"ticker": "SPY", "target_weight": 20}}).json()
    assert j["focus"] == "SPY"
    assert j["thresholds"]["return_breakeven"]["direction"] == "below"


def test_focus_that_does_not_move_is_rejected():
    r = c.post("/api/audit", json={**BODY, "focus": "TLT"})
    assert r.status_code == 422 and "doesn't change" in r.json()["detail"]


def test_overflowing_holdings():
    r = c.post("/api/evaluate", json={"current": {"SPY": 1e308, "XLK": 1e308}, "proposed": {"SPY": 1}})
    assert r.status_code == 200
    assert r.json()["result"]["turnover"] == 1.0


def test_blend_axis_base_point_matches_mu_mode():
    j = c.post("/api/map", json={**BODY, "x_axis": "blend_weight", "y_axis": "cost_bps",
                                 "assumptions": {"mu_mode": "historical"}}).json()
    assert j["base_point"]["x"] == 1.0 and j["notes"]


def test_map_rejects_booleans():
    assert c.post("/api/map", json={**BODY, "x_values": [True, False]}).status_code == 422


def test_universe_window_axis_has_defaults():
    u = c.get("/api/universe").json()
    assert u["map_axes"]["window"]["default"] == [w["id"] for w in u["windows"]]


def test_validate():
    v = c.post("/api/validate", json={"current": BODY["current"]}).json()
    assert set(v["strategies"]) == {"do_nothing", "follow", "audited"}
    assert v["strategies"]["do_nothing"]["total_turnover"] == 0
