"""Plain-language findings built only from numbers the audit computed
(owner: Parth).

No language model here on purpose: every sentence is a template filled from
the report, so the explanation can't say something the math didn't. If we
add an LLM later it may rephrase these findings, never replace them, and
tests/test_explain_report.py has to keep passing.
"""
from __future__ import annotations

from .data import asset_name

MU_MODE_TEXT = {
    "historical": "historical average returns from the estimation window",
    "assumptions": "long-run return assumptions",
    "blend": "a {b:.0%} / {a:.0%} blend of historical returns and long-run assumptions",
}


# ------------------------------------------------------------ formatting

def pct(x: float, digits: int = 2, signed: bool = False) -> str:
    v = x * 100
    if abs(v) < 0.5 * 10 ** -digits:
        v = 0.0  # never print "-0.00%"
    return f"{v:+.{digits}f}%" if signed else f"{v:.{digits}f}%"


def bps(x: float) -> str:
    if x < 0.1:
        return "under 0.1 bps"
    return f"{x:.1f} bps" if x < 10 else f"{x:.0f} bps"


def duration(years: float) -> str:
    if years < 1 / 12:
        return "less than a month"
    if years < 1:
        m = round(years * 12)
        return f"{m} month" + ("s" if m != 1 else "")
    return f"{years:.1f} years"


def join(items: list[str]) -> str:
    # window labels have commas inside them, so separate items with semicolons
    if len(items) <= 1:
        return "".join(items)
    if len(items) == 2:
        return f"{items[0]} and {items[1]}"
    return "; ".join(items[:-1]) + f"; and {items[-1]}"


def label(ticker: str) -> str:
    name = asset_name(ticker)
    return f"{ticker} ({name})" if name != ticker else ticker


def mu_text(a: dict) -> str:
    return MU_MODE_TEXT[a["mu_mode"]].format(b=a["blend_weight"], a=1 - a["blend_weight"])


def return_condition(focus: str, rb: dict) -> str:
    req, assumed = rb["required_focus_return"], rb["assumed_focus_return"]
    tail = f"(the model currently assumes {pct(assumed, 1)})"
    if rb["direction"] == "above":
        if req < 0:
            return (f"{focus} only needs to average more than {pct(req, 1)} a year, so it could lose up to "
                    f"{pct(-req, 1)} a year on average and the change would still come out ahead {tail}")
        return f"{focus} needs an average return of at least {pct(req, 1)} a year {tail}"
    if req < 0:
        return (f"{focus} would have to average less than {pct(req, 1)} a year, i.e. lose more than "
                f"{pct(-req, 1)} a year, for cutting it to come out ahead {tail}")
    return f"{focus} needs an average return of at most {pct(req, 1)} a year {tail}"


# ------------------------------------------------------------ findings

def _base_case(r: dict) -> dict:
    f, base = r["focus"], r["base"]
    cur_w = r["portfolios"]["current"]["weights"].get(f, 0.0)
    prop_w = r["portfolios"]["proposed"]["weights"].get(f, 0.0)
    verb = {"helps": "better than", "hurts": "worse than", "neutral": "about the same as"}[base["outcome"]]
    return {
        "id": "base_case",
        "title": "Compared with doing nothing",
        "text": (
            f"Moving {label(f)} from {cur_w:.0%} to {prop_w:.0%} changes expected return by "
            f"{pct(base['delta_expected_return'], signed=True)} a year and volatility by "
            f"{pct(base['delta_volatility'], signed=True)}. After the risk penalty and "
            f"{pct(base['cost_drag'], 3)} a year of trading costs, the net effect is "
            f"{pct(base['net_benefit'], signed=True)} a year: {verb} doing nothing."
        ),
        "evidence": {k: base[k] for k in ("delta_expected_return", "delta_volatility", "delta_risk_penalty",
                                          "cost_drag", "net_benefit", "outcome")},
    }


def _needs(r: dict) -> dict:
    a, th, f, base = r["assumptions"], r["thresholds"], r["focus"], r["base"]
    needs, notes = [], []
    rb = th.get("return_breakeven")
    if rb:
        needs.append(return_condition(f, rb))
    ra = th.get("risk_aversion_breakeven")
    if ra:
        if ra["status"] == "threshold":
            needs.append(f"your risk aversion needs to be {ra['helps_when']} {ra['value']:.1f} "
                         f"(you set {a['risk_aversion']:g})")
        elif ra["status"] == "never":
            notes.append("No level of risk tolerance rescues it on its own: it adds risk without enough extra return.")
        else:
            notes.append("It lowers risk enough to come out ahead at any level of risk aversion, as long as returns hold up.")
    if th.get("cost_breakeven_bps") is not None:
        needs.append(f"trading costs need to stay under {bps(th['cost_breakeven_bps'])} (you set {a['cost_bps']:g})")
    elif th.get("gross_benefit", 0) <= 0:
        notes.append("Even with zero trading costs it doesn't come out ahead, so costs aren't what's holding it back.")
    if th.get("min_horizon_years") is not None:
        needs.append(f"you need to hold it for more than {duration(th['min_horizon_years'])} to earn back the trading costs")

    if needs:
        text = "For the change to come out ahead of doing nothing at all, " + "; ".join(needs) + "."
    else:
        text = "No single assumption flips this result on its own."
    if notes:
        text += " " + " ".join(notes)

    band = a["neutral_band"] / 100
    if base["net_benefit"] > 0 and needs:
        if base["outcome"] == "helps":
            text += " All of these already hold at your base case; they show how much room there is before the answer flips."
        else:
            text += (f" All of these already hold, but the advantage ({pct(base['net_benefit'], signed=True)} a year) "
                     f"is inside the {pct(band)} band, so it counts as no real difference.")
    text += " Each condition holds the other assumptions at your base case."
    return {"id": "what_needs_to_be_true", "title": "What needs to be true for the change to help",
            "text": text, "evidence": th}


def window_counts_text(ws: list[dict]) -> str:
    n = len(ws)
    counts = [("helps", sum(w["outcome"] == "helps" for w in ws)),
              ("hurts", sum(w["outcome"] == "hurts" for w in ws)),
              ("makes little difference", sum(w["outcome"] == "neutral" for w in ws))]
    for name, k in counts:
        if k == n:
            return f"the change {name} in all {n}"
    parts = [f"{name} in {k}" for name, k in counts if k]
    return "the change " + join(parts)


def _windows(r: dict) -> dict:
    ws = r["windows"]
    helps = [w for w in ws if w["outcome"] == "helps"]
    hurts = [w for w in ws if w["outcome"] == "hurts"]
    text = f"Re-estimating on {len(ws)} different slices of history, {window_counts_text(ws)}."
    if helps and hurts:
        text += (f" It looks good using {join([w['label'].lower() for w in helps])}, but not using "
                 f"{join([w['label'].lower() for w in hurts])}, so the answer depends on which past you trust.")
    elif helps:
        text += " No tested period turns it against you."
    elif hurts:
        text += " No tested period supports it."
    return {"id": "windows", "title": "Does it depend on the historical period?", "text": text,
            "evidence": [{k: w[k] for k in ("id", "label", "net_benefit", "outcome")} for w in ws]}


def _robustness(r: dict) -> dict:
    v, steps, a, f = r["verdict"], r["smaller_steps"], r["assumptions"], r["focus"]
    neutral = max(0.0, 1 - v["hit_rate"] - v["hurt_rate"])
    return {
        "id": "robustness",
        "title": "How often does it survive?",
        "text": (f"Across {steps['scenario_count']} tested combinations of historical window, {f} return "
                 f"(±2 points around your assumption) and trading cost, the full change helps in "
                 f"{v['hit_rate']:.0%}, hurts in {v['hurt_rate']:.0%} and makes no real difference in "
                 f"{neutral:.0%}. Differences under {pct(a['neutral_band'] / 100)} a year count as no real difference."),
        "evidence": {"hit_rate": v["hit_rate"], "hurt_rate": v["hurt_rate"], "neutral_rate": neutral,
                     "scenario_count": steps["scenario_count"]},
    }


def _smaller(r: dict) -> dict:
    act, f = r["action"], r["focus"]
    full_moved = r["base"]["turnover"] / 2  # turnover counts buys and sells, so the money moved is half
    if act["kind"] == "smaller_change":
        row = act["row"]
        share = row["share_of_full_benefit"]
        if share is None or share <= 0:
            share_txt = ""
        elif share > 1:
            share_txt = ", does better than the full change even in the base case"
        else:
            share_txt = f", keeps {share:.0%} of the full change's base-case benefit"
        text = (f"A smaller move, {label(f)} to {row['weights'].get(f, 0.0):.0%} ({act['alpha']:.0%} of the proposed "
                f"change), helps in {row['hit_rate']:.0%} of the tested scenarios{share_txt}, and moves "
                f"{row['turnover'] / 2:.0%} of the portfolio's value instead of {full_moved:.0%}.")
    elif act["kind"] == "keep_current":
        text = ("No version of the change, full or partial, comes out clearly ahead of doing nothing in at least "
                "three quarters of the tested scenarios. Keeping the current allocation, and paying no trading "
                "costs, is the more defensible choice under these tests.")
    else:
        text = ("The full proposed change scores best. Smaller versions give up benefit without making it "
                "less likely to be wrong.")
    return {"id": "smaller_change", "title": "Would a smaller change do?", "text": text,
            "evidence": {"recommended_alpha": act["alpha"], "kind": act["kind"]}}


def _limits(r: dict) -> dict:
    a = r["assumptions"]
    return {
        "id": "limits",
        "title": "What this audit can't tell you",
        "text": (f"These results come from one model (mean-variance, risk aversion {a['risk_aversion']:g}), "
                 f"{mu_text(a)}, and covariances from past daily returns. Returns here are arithmetic averages "
                 "(what this model needs); a compound growth rate runs lower, by roughly half the variance. "
                 "Volatility is measured from daily returns; weekly or monthly data gives somewhat lower "
                 "estimates, which would make risk-adding changes look a little better. "
                 "Real future returns can fall outside "
                 "every range tested here, and taxes aren't included. This audits the proposal with our own "
                 "disclosed model; it can't reconstruct how another tool reached its recommendation, and it "
                 "isn't personal financial advice."),
        "evidence": {"mu_mode": a["mu_mode"], "blend_weight": a["blend_weight"], "risk_aversion": a["risk_aversion"]},
    }


def explain(r: dict) -> dict:
    findings = [_base_case(r), _needs(r), _windows(r), _robustness(r), _smaller(r), _limits(r)]
    a, act, f = r["assumptions"], r["action"], r["focus"]
    rb = r["thresholds"].get("return_breakeven")
    window_label = next((w["label"] for w in r["windows"] if w["is_base"]), a["window"])

    parts = [r["verdict"]["headline"]]
    if rb:
        parts.append(f"Its break-even: {return_condition(f, rb)}.")
    if act["kind"] == "smaller_change" and r["verdict"]["code"] in ("HURTS", "NO_MEANINGFUL_BENEFIT"):
        # the objective is concave, so a full move can overshoot while a partial one helps
        parts.append(f"The full change overshoots, but a smaller move ({act['alpha']:.0%} of the proposed change) "
                     "does help across the tested assumptions.")
    else:
        parts.append({
            "keep_current": "Keeping your current allocation avoids trading costs and is the more defensible choice under these tests.",
            "smaller_change": f"A smaller move ({act['alpha']:.0%} of the proposed change) holds up better across the tested assumptions.",
            "proposed_change": "The full change holds up at least as well as any smaller version.",
        }[act["kind"]])
    parts.append(f"(Base window: {window_label.lower()}; expected returns: {mu_text(a)}.)")
    return {"summary": " ".join(parts), "findings": findings}
