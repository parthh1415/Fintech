# Engine interface

This is what `backend/hedgewise/engine.py` must export. The API and report call nothing else.

Today every item below comes from `hedgewise/standin/`. Aha's and Sunny's modules replace it by providing the same names with the same behaviour.

`backend/tests/test_engine_contract.py` is the executable version of this page. If the tests pass, the swap is safe.

Conventions:
- Weights are pandas Series indexed by the 11 tickers in universe order and summing to 1.
- Rates are annual decimals.
- Bad user input raises `AuditInputError`, which the API turns into a 422.

## Inputs and helpers (Aha)

| Name | Does |
|---|---|
| `AuditInputError` | Exception (a `ValueError` subclass) for any user-input problem. The message is shown to the user |
| `normalize(holdings, label)` | Dict of dollars or weights → weights Series. Rejects unknown tickers, negatives, non-finite values and zero totals |
| `apply_change(current, ticker, target_weight_pct)` | Sets one fund to `target_pct`% and scales every other fund by the same factor |
| `pick_focus(current, proposed, focus)` | Returns the focus ticker: the user's choice, or the biggest weight increase. Raises if current equals proposed |

## Assumptions (Aha)

`Assumptions` is a frozen dataclass with these fields and defaults:

| Field | Default |
|---|---|
| mu_mode | "blend" |
| blend_weight | 0.5 |
| window | "recent_5y" |
| risk_aversion | 3.0 |
| cost_bps | 10.0 |
| horizon_years | 3.0 |
| return_shift | 0.0 (pp) |
| neutral_band | 0.10 (% a year) |

Methods: `.with_(**changes)` returns a modified copy; `.as_dict()` returns a plain dict.

## Core evaluation (Aha)

**`run(current, proposed, assumptions, focus)`** scores one point. It returns a dict with:
- `current` / `proposed`: each `{expected_return, volatility, variance}`
- `utility_current`, `utility_proposed`
- `delta_expected_return`, `delta_volatility`, `delta_risk_penalty`
- `gross_benefit`, `turnover`, `one_off_cost`, `cost_drag`, `net_benefit`
- `outcome`: "helps", "neutral" or "hurts"
- `focus_expected_return`

**`thresholds(current, proposed, assumptions, focus)`** returns:
- `focus`, `focus_weight_change`, `gross_benefit`
- `return_breakeven`: `{required_focus_return, required_focus_return_to_help, assumed_focus_return, shift_to_breakeven, shift_to_help, direction}`, or None. The `_to_help` pair is where net reaches +band, i.e. where the label turns "helps"
- `cost_breakeven_bps`: number or None
- `risk_aversion_breakeven`: `{value, helps_when, status}`, or None. `status` is one of:
  - "threshold": a real γ\* exists
  - "never": no positive γ makes it help
  - "always": it helps at any positive γ
- `min_horizon_years`: number or None

Every non-None value, plugged back in, gives a net benefit of 0 (for γ\*, only when `status` is "threshold"; the `_to_help` values give +band).

**`audit(current, proposed, assumptions, focus=None)`** returns a dict with:
- `focus`, `assumptions`, `base`, `portfolios`, `thresholds`
- `windows`, `return_curve`, `costs`
- `smaller_steps`, `verdict`, `action`

Field lists are in [API_CONTRACT.md](API_CONTRACT.md). The audit endpoint returns this dict plus `explanation` and `reproducibility`. The rules for the grid, recommended step and verdict are in [PLAN.md §3](PLAN.md#3-decisions-we-already-made-dont-relitigate-without-the-group).

**`assumption_map(current, proposed, assumptions, focus, x_axis, y_axis, x_values=None, y_values=None)`** returns the `/api/map` response.

**`MAP_AXES`** maps each axis name to its label, default values, and min/max for numeric axes.

**`SCENARIO_SHIFTS`** is the list of focus-return shifts (pp) used in the grid: currently −2, −1, 0, 1, 2.

## Estimation (Sunny)

| Name | Does |
|---|---|
| `windows(as_of=None)` | List of window objects (`id`, `label`, `start`, `end`, `.describe()`). With `as_of`, every window ends on or before that date. Windows shorter than 120 trading days are dropped, and so are inverted ones and **duplicate spans** (common for early `as_of` dates) |
| `window_by_id(id, as_of=None)` | Returns one window. Raises `KeyError` with a readable message for unknown ids |

Internally the engine also needs an `estimate(window, mu_mode, blend_weight)` that returns an `Estimate` object with attributes `mu`, `sigma`, `mu_hist`, `mu_assumed`, `window` and `n_days` (audit and validation read them as attributes). The API doesn't call it directly.

## Validation (Sunny)

**`walk_forward(start_weights, assumptions, lookback_years=3, rebalance_months=12, max_weight=0.6)`** returns the `/api/validate` response.

**Hard requirement:** each entry in `decisions` carries `data_through`, which must be earlier than `date`. That's the no-look-ahead check.
