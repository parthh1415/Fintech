# API contract v1.2

Owner: **Parth** (implements it) · Consumer: **JP** · Engine behind it: **Aha** + **Sunny**

Change this file only by agreement in the group chat. Bump the version at the top, and note the change in your `context/` file.

**v1.1 (28 Nov):** brought in line with the implementation after review.
- Exact key names.
- Nullable fields marked.
- `risk_aversion_breakeven.status` added.
- Focus defaults to the `change` fund.
- Unknown fields and NaN/Infinity are rejected.
- Extra reproducibility fields documented.

**v1.2 (28 Nov):** additive only. `return_breakeven` gains `required_focus_return_to_help` and `shift_to_help`, so the slider can show the neutral zone between break-even and "helps".

The source of truth for shapes is now the real responses in [api-samples/](api-samples/).

## Units (the #1 source of integration bugs)
- **Inputs** use human units:
  - trading cost in **bps**
  - return shift in **percentage points**
  - neutral band in **% per year**
  - target weight in **%**
  - holdings in **dollars or weights** (the server normalises them to 100%)
- **Outputs** use decimals:
  - every return, volatility and benefit is an **annual decimal** (0.01 = 1% a year)
  - every weight is a **fraction** (0.25 = 25%)
- Outcome labels are always exactly `helps`, `neutral` or `hurts`.
- Errors return HTTP **422** with `detail`. That's a readable string for business errors (unknown ticker, current = proposed, bad window, focus that doesn't move) or FastAPI's validation list (`[{loc, msg, type, …}]`) for schema errors. The frontend must handle both. Examples are `api-samples/error_unknown_ticker.json` and `error_schema.json`.
- **Unknown fields are rejected** (422), so a typo like `cost` for `cost_bps` fails loudly. **NaN and Infinity are rejected** everywhere.

## Shared request body ("audit request")

| Field | Type | Notes |
|---|---|---|
| current | map ticker → number | required; dollars or weights |
| proposed | map ticker → number | send **exactly one** of `proposed` / `change` |
| change | object: ticker, target_weight (%) | "set this fund to X%"; the other funds scale proportionally |
| focus | ticker, optional | asset whose return gets stress-tested. Default: the `change` fund (even when it's being cut), or the biggest weight increase for `proposed`. Must be a fund whose weight actually changes, or the request gets a 422 |
| assumptions | object, optional | fields below; any missing field uses its default |

**assumptions fields:**

| Field | Default | Range |
|---|---|---|
| mu_mode | blend | historical, assumptions, blend |
| blend_weight | 0.5 | 0–1 (weight on history) |
| window | recent_5y | one of the window ids from `/api/universe` |
| risk_aversion | 3 | > 0, ≤ 50 |
| cost_bps | 10 | 0–1000 |
| horizon_years | 3 | 0.25–30 |
| return_shift | 0 | −20 to 20 (pp, applied to the focus asset) |
| neutral_band | 0.10 | 0–5 (% per year) |

## Endpoints

| Method + path | Purpose | Speed target |
|---|---|---|
| GET /api/health | `ok`, `version`, `engine_source` ("standin" or "team"), `data_through` (last price date) | instant |
| GET /api/universe | `assets` (ticker, name, group, expected_return in %), `assumption_note`, `windows` (id, label, start, end), `defaults` (the assumptions), `map_axes` (an **object keyed by axis id**, each `{label, default}`, where `default` is a list of values and the window axis lists the window ids), `data` (fingerprint: prices_sha256, universe_sha256, first_date, last_date, trading_days, tickers, source, assumption_source), `demo` (current, change, story) | instant |
| POST /api/audit | full decision report (below) | < 0.5 s |
| POST /api/evaluate | single point for live sliders: focus, assumptions, result (same fields as `base` below), thresholds | < 50 ms |
| POST /api/map | audit request + x_axis, y_axis (two different of: return_shift, cost_bps, risk_aversion, horizon_years, blend_weight, window) + optional x_values / y_values; max 2,500 cells | < 0.3 s |
| POST /api/validate | current, assumptions, lookback_years (3), rebalance_months (12), max_weight (0.6). `assumptions.window` is checked but not used, since walk-forward builds its own windows as of each date | ~2 s at defaults, ~5.5 s at 3-month rebalancing; run it from a button |
| POST /api/report.md | audit request → Markdown report as text | < 0.5 s |

## `/api/audit` response, top-level fields

| Field | Contents |
|---|---|
| focus | ticker |
| assumptions | echo of the assumptions actually used |
| base | delta_expected_return, delta_volatility, delta_risk_penalty, gross_benefit, turnover, one_off_cost, cost_drag, net_benefit, outcome, focus_expected_return, utility_current, utility_proposed, current {expected_return, volatility, variance}, proposed {same} |
| portfolios | current / proposed / recommended, each: weights, expected_return, volatility, risk_adjusted_return, largest_holding, largest_weight, effective_holdings, group_weights |
| thresholds | `focus`, `focus_weight_change`, `gross_benefit`, plus:<br>• `return_breakeven` {required_focus_return (net = 0), required_focus_return_to_help (net = +band, where the label turns "helps"), assumed_focus_return (already includes the request's return_shift), shift_to_breakeven, shift_to_help, direction: above/below} or **null** (when the focus weight doesn't change)<br>• `cost_breakeven_bps` or **null** (when gross benefit ≤ 0)<br>• `risk_aversion_breakeven` {value, helps_when: below/above, status: threshold/never/always} or **null**. **`value` only means something when `status` is "threshold"**; "never" means no positive γ helps, "always" means it helps at any γ<br>• `min_horizon_years` or **null** |
| windows | list: id, label, start, end, is_base, net_benefit, delta_expected_return, delta_volatility, outcome, focus_historical_return, focus_expected_return |
| return_curve | list: shift, focus_expected_return, net_benefit, outcome. Offsets run −5 to +5 pp in 0.25 steps **around the request's return_shift**; `shift` echoes the absolute value (base + offset) |
| costs | list: cost_bps, is_base, one_off_cost, net_benefit, outcome. Covers 0, 5, 10, 25, 50, 100, 200 plus the base cost, sorted ascending; `cost_bps` may be an int or a float |
| smaller_steps | `rows` (alpha, weights, base_net_benefit, share_of_full_benefit (**null** when the full change doesn't help), turnover, largest_weight, hit_rate, hurt_rate, p25_net_benefit, median_net_benefit, worst_net_benefit), `recommended_alpha`, `smallest_alpha_for_80pct` (**nullable**), `scenario_count` |
| verdict | code (HURTS, NO_MEANINGFUL_BENEFIT, ROBUST, FRAGILE, TOO_UNCERTAIN), headline, hit_rate, hurt_rate |
| action | kind (keep_current, smaller_change, proposed_change), alpha, weights, row (the smaller_steps row for that alpha). The verdict judges the **full** change and the action is the best step, so "HURTS + smaller_change" is valid: the full move overshoots while a partial one helps, and the summary says so |
| explanation | summary, findings: list of {id, title, text, evidence}. ids: base_case, what_needs_to_be_true, windows, robustness, smaller_change, limits |
| reproducibility | report_id, engine_version, engine_source, generated_at, inputs (full-precision weights, focus and assumptions; resubmitting them reproduces the same report_id), data {prices_sha256, universe_sha256, first_date, last_date, trading_days, tickers, source, assumption_source}, model {formulas + rules as text}, units, disclaimer |

## `/api/map` response
focus, x {axis, label, values}, y {same}, net_benefit (rows = y, columns = x), outcome (same shape), base_point {x, y}, counts {helps, neutral, hurts}, model (text), assumptions, notes (list of strings).

Axis values must be numbers within the axis range (booleans are rejected), or window ids for the window axis. A `blend_weight` axis forces mu_mode to blend: "historical" sits at weight 1 and "assumptions" at weight 0, `base_point` is placed accordingly, and a note says so.

## `/api/validate` response
- **period** {start, end}, **rebalances**
- **strategies**: do_nothing, follow, audited. Each has cagr, volatility, return_per_risk (**nullable**), max_drawdown, total_turnover, total_cost (the sum of each rebalance's cost as a fraction of portfolio value), trades, allocation_instability, final_value (growth of 1.0), and curve (monthly date + value).
- **decisions**: one per rebalance date: `date`, `data_through` (the last day of data the decision saw, always before `date`), `recommended` (weights), `audited_alpha`.
- **recommender** (description text) and **notes**.

## Sample responses
Real responses for the demo request are in [`docs/api-samples/`](api-samples/): health, universe, audit, evaluate (+ a slider example), map (+ a window × risk-aversion map), validate (curves trimmed), two error examples, and report.md. Regenerate them with `backend/scripts/make_samples.py` whenever the shape or data changes.
