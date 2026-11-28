"""HTTP layer (owner: Parth). Thin on purpose: validate, call the engine,
return JSON that matches docs/API_CONTRACT.md.

Run:  cd backend && .venv/bin/uvicorn hedgewise.api:app --reload --port 8000
Docs: http://localhost:8000/docs
"""
from __future__ import annotations

import os
from typing import Literal

from fastapi import FastAPI, HTTPException, Request
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, PlainTextResponse
from pydantic import BaseModel, ConfigDict, Field, StrictFloat, StrictInt, StrictStr, model_validator

from . import __version__
from .data import fingerprint, load_universe
from .engine import (ENGINE_SOURCE, MAP_AXES, Assumptions, AuditInputError, apply_change, assumption_map,
                     normalize, pick_focus, run, thresholds, walk_forward, window_by_id, windows)
from .report import build_report, jsonable, to_markdown

app = FastAPI(title="HEDGEWISE API", version=__version__)
app.add_middleware(
    CORSMiddleware,
    allow_origins=os.environ.get("HEDGEWISE_CORS", "http://localhost:3000,http://127.0.0.1:3000").split(","),
    allow_methods=["*"],
    allow_headers=["*"],
)

@app.exception_handler(RequestValidationError)
async def validation_error(_: Request, exc: RequestValidationError):
    # FastAPI's default handler echoes the bad input back, and a NaN in there
    # makes the error response itself unserialisable (a 500). Scrub it first.
    return JSONResponse(status_code=422, content={"detail": jsonable(jsonable_encoder(exc.errors()))})


class Strict(BaseModel):
    # typo'd fields ("cost" for "cost_bps") should fail loudly, not silently use defaults
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)


DEFAULTS = Assumptions()
AxisName = Literal["return_shift", "cost_bps", "risk_aversion", "horizon_years", "blend_weight", "window"]

DEMO = {
    "current": {"SPY": 8000, "XLK": 4000, "VEA": 2000, "AGG": 5000, "GLD": 1000},
    "change": {"ticker": "XLK", "target_weight": 40},
    "story": "An investing tool suggested increasing my technology allocation from 20% to 40%.",
}


class AssumptionsIn(Strict):
    mu_mode: Literal["historical", "assumptions", "blend"] = DEFAULTS.mu_mode
    blend_weight: float = Field(DEFAULTS.blend_weight, ge=0, le=1)
    window: str = DEFAULTS.window
    risk_aversion: float = Field(DEFAULTS.risk_aversion, gt=0, le=50)
    cost_bps: float = Field(DEFAULTS.cost_bps, ge=0, le=1000)
    horizon_years: float = Field(DEFAULTS.horizon_years, ge=0.25, le=30)
    return_shift: float = Field(DEFAULTS.return_shift, ge=-20, le=20, description="percentage points")
    neutral_band: float = Field(DEFAULTS.neutral_band, ge=0, le=5, description="% per year")

    def to_domain(self) -> Assumptions:
        return Assumptions(**self.model_dump())


class ChangeIn(Strict):
    ticker: str
    target_weight: float = Field(..., ge=0, le=100, description="percent")


class AuditIn(Strict):
    current: dict[str, float] = Field(..., description="ticker -> dollars or weights; normalised to 100%")
    proposed: dict[str, float] | None = Field(None, description="full proposed portfolio (dollars or weights)")
    change: ChangeIn | None = Field(None, description="or: set one fund to a target %, scale the rest")
    focus: str | None = Field(None, description=("asset whose return gets stress-tested; default = the fund in "
                                                  "`change`, or the biggest increase for `proposed`"))
    assumptions: AssumptionsIn = Field(default_factory=AssumptionsIn)

    @model_validator(mode="after")
    def one_proposal(self):
        if (self.proposed is None) == (self.change is None):
            raise ValueError("send exactly one of `proposed` or `change`")
        return self

    def portfolios(self):
        cur = normalize(self.current, "current")
        prop = (apply_change(cur, self.change.ticker, self.change.target_weight) if self.change is not None
                else normalize(self.proposed, "proposed"))
        return cur, prop

    def focus_for(self) -> str | None:
        # "set SPY to 20%" is a decision about SPY, even when the biggest
        # increase lands on some other fund that soaks up the difference
        if self.focus:
            return self.focus
        return self.change.ticker if self.change is not None else None


class MapIn(AuditIn):
    x_axis: AxisName = "return_shift"
    y_axis: AxisName = "cost_bps"
    x_values: list[StrictInt | StrictFloat | StrictStr] | None = None  # strict: no true -> 1.0
    y_values: list[StrictInt | StrictFloat | StrictStr] | None = None


class ValidateIn(Strict):
    current: dict[str, float]
    assumptions: AssumptionsIn = Field(default_factory=AssumptionsIn)
    lookback_years: int = Field(3, ge=1, le=10)
    rebalance_months: int = Field(12, ge=3, le=36)
    max_weight: float = Field(0.6, gt=0.1, le=1)


def _guard(fn):
    """Engine input problems become 422s with a readable message."""
    try:
        return jsonable(fn())
    except AuditInputError as e:
        raise HTTPException(status_code=422, detail=str(e))
    except KeyError as e:
        raise HTTPException(status_code=422, detail=str(e.args[0]) if e.args else "unknown key")
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e))


@app.get("/api/health")
def health():
    return {"ok": True, "version": __version__, "engine_source": ENGINE_SOURCE, "data_through": fingerprint()["last_date"]}


@app.get("/api/universe")
def universe():
    u = load_universe()
    return jsonable({
        "assets": u["assets"],
        "assumption_note": u.get("_note", ""),
        "windows": [w.describe() for w in windows()],
        "defaults": AssumptionsIn().model_dump(),
        "map_axes": {k: {"label": v["label"],
                         "default": v["default"] if v["default"] is not None else [w.id for w in windows()]}
                     for k, v in MAP_AXES.items()},
        "data": fingerprint(),
        "demo": DEMO,
    })


@app.post("/api/audit")
def audit_endpoint(body: AuditIn):
    def go():
        cur, prop = body.portfolios()
        return build_report(cur, prop, body.assumptions.to_domain(), body.focus_for())
    return _guard(go)


@app.post("/api/evaluate")
def evaluate(body: AuditIn):
    """Cheap single-point evaluation for live sliders."""
    def go():
        cur, prop = body.portfolios()
        a = body.assumptions.to_domain()
        window_by_id(a.window)
        focus = pick_focus(cur, prop, body.focus_for())
        return {"focus": focus, "assumptions": a.as_dict(), "result": run(cur, prop, a, focus),
                "thresholds": thresholds(cur, prop, a, focus)}
    return _guard(go)


@app.post("/api/map")
def map_endpoint(body: MapIn):
    def go():
        cur, prop = body.portfolios()
        return assumption_map(cur, prop, body.assumptions.to_domain(), body.focus_for(),
                              body.x_axis, body.y_axis, body.x_values, body.y_values)
    return _guard(go)


@app.post("/api/validate")
def validate_endpoint(body: ValidateIn):
    def go():
        cur = normalize(body.current, "current")
        # walk-forward builds its own windows as of each date, but a bad id is still a client bug
        window_by_id(body.assumptions.window)
        return walk_forward(cur, body.assumptions.to_domain(), body.lookback_years,
                            body.rebalance_months, body.max_weight)
    return _guard(go)


@app.post("/api/report.md", response_class=PlainTextResponse)
def report_markdown(body: AuditIn):
    def go():
        cur, prop = body.portfolios()
        return to_markdown(build_report(cur, prop, body.assumptions.to_domain(), body.focus_for()))
    try:
        return go()
    except AuditInputError as e:
        raise HTTPException(status_code=422, detail=str(e))
    except (KeyError, ValueError) as e:
        raise HTTPException(status_code=422, detail=str(e.args[0]) if e.args else str(e))
