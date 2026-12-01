"""Regenerate docs/api-samples/ from the live engine.

JP builds the frontend against these files, so re-run this whenever the
response shape or the data snapshot changes, and commit the result.

    cd backend && .venv/bin/python scripts/make_samples.py
"""
import json
import sys
from pathlib import Path

from fastapi.testclient import TestClient

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from hedgewise.api import DEMO, app  # noqa: E402

OUT = Path(__file__).resolve().parents[2] / "docs" / "api-samples"


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    c = TestClient(app)
    req = {"current": DEMO["current"], "change": DEMO["change"]}

    def post(path, body):
        r = c.post(path, json=body)
        r.raise_for_status()
        return r.json()

    validate = post("/api/validate", {"current": req["current"]})
    # full daily-ish curves are ~200 points per strategy; keep the sample readable
    for s in validate["strategies"].values():
        s["curve"] = s["curve"][:6] + [{"_note": "trimmed in the sample; the live API returns every month"}]

    samples = {
        "request": req,
        "health": c.get("/api/health").json(),
        "universe": c.get("/api/universe").json(),
        "audit": post("/api/audit", req),
        "evaluate": post("/api/evaluate", req),
        "evaluate_slider_example": post("/api/evaluate", {**req, "assumptions": {"return_shift": 2.5}}),
        "map": post("/api/map", req),
        "map_window_by_risk": post("/api/map", {**req, "x_axis": "window", "y_axis": "risk_aversion"}),
        "validate": validate,
        "error_unknown_ticker": c.post("/api/audit", json={**req, "current": {"FOO": 1}}).json(),
        "error_schema": c.post("/api/audit", json={"current": req["current"]}).json(),
    }
    for name, body in samples.items():
        (OUT / f"{name}.json").write_text(json.dumps(body, indent=1) + "\n")
    (OUT / "report.md").write_text(c.post("/api/report.md", json=req).text)
    print(f"wrote {len(samples) + 1} files to {OUT}")


if __name__ == "__main__":
    main()
