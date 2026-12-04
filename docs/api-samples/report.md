# HEDGEWISE decision report

Report `bd52802fa3c5e2d9` · engine 0.1.0 (standin) · generated 2026-12-03T19:13:22+00:00

**Verdict: Hurts.** Not supported: under your own assumptions the change is worse than doing nothing. Its break-even: XLK needs an average return of at least 15.0% a year (the model currently assumes 14.0%). Keeping your current allocation avoids trading costs and is the more defensible choice under these tests. (Base window: last 5 years; expected returns: a 50% / 50% blend of historical returns and long-run assumptions.)

## Findings

### Compared with doing nothing

Moving XLK (US Technology Sector) from 20% to 40% changes expected return by +1.23% a year and volatility by +3.00%. After the risk penalty and 0.013% a year of trading costs, the net effect is -0.20% a year: worse than doing nothing.

### What needs to be true for the change to help

For the change to come out ahead of doing nothing at all, XLK needs an average return of at least 15.0% a year (the model currently assumes 14.0%); your risk aversion needs to be below 2.6 (you set 3). Even with zero trading costs it doesn't come out ahead, so costs aren't what's holding it back. Each condition holds the other assumptions at your base case.

### Does it depend on the historical period?

Re-estimating on 6 different slices of history, the change helps in 2; hurts in 3; and makes little difference in 1. It looks good using last 10 years and everything except the last 3 years, but not using last 3 years; last 5 years; and 2007-2015 (crisis and recovery era), so the answer depends on which past you trust.

### How often does it survive?

Across 60 tested combinations of historical window, XLK return (±2 points around your assumption) and trading cost, the full change helps in 37%, hurts in 43% and makes no real difference in 20%. Differences under 0.10% a year count as no real difference.

### Would a smaller change do?

No version of the change, full or partial, comes out clearly ahead of doing nothing in at least three quarters of the tested scenarios. Keeping the current allocation, and paying no trading costs, is the more defensible choice under these tests.

### What this audit can't tell you

These results come from one model (mean-variance, risk aversion 3), a 50% / 50% blend of historical returns and long-run assumptions, and covariances from past daily returns. Returns here are arithmetic averages (what this model needs); a compound growth rate runs lower, by roughly half the variance. Volatility is measured from daily returns; weekly or monthly data gives somewhat lower estimates, which would make risk-adding changes look a little better. Real future returns can fall outside every range tested here, and taxes aren't included. This audits the proposal with our own disclosed model; it can't reconstruct how another tool reached its recommendation, and it isn't personal financial advice.

## Portfolios

| Fund | Current | Proposed | Recommended |
|---|---:|---:|---:|
| AGG | 25.0% | 18.8% | 25.0% |
| GLD | 5.0% | 3.8% | 5.0% |
| SPY | 40.0% | 30.0% | 40.0% |
| VEA | 10.0% | 7.5% | 10.0% |
| XLK | 20.0% | 40.0% | 20.0% |
| **Expected return** | 9.06% | 10.29% | 9.06% |
| **Volatility** | 14.25% | 17.25% | 14.25% |

## Estimation windows

| Window | Period | Net benefit / yr | Outcome |
|---|---|---:|---|
| Last 3 years | 2023-11-27 to 2026-11-27 | -0.24% | hurts |
| Last 5 years (base) | 2021-11-27 to 2026-11-27 | -0.20% | hurts |
| Last 10 years | 2016-11-27 to 2026-11-27 | +0.31% | helps |
| Full history (since 2007, includes 2008 crisis) | 2007-07-27 to 2026-11-27 | +0.06% | neutral |
| Everything except the last 3 years | 2007-07-27 to 2023-11-27 | +0.11% | helps |
| 2007-2015 (crisis and recovery era) | 2007-07-27 to 2015-12-31 | -0.28% | hurts |

## Trading costs

| Cost (bps) | Net benefit / yr | Outcome |
|---:|---:|---|
| 0 | -0.18% | hurts |
| 5 | -0.19% | hurts |
| 10 (base) | -0.20% | hurts |
| 25 | -0.22% | hurts |
| 50 | -0.25% | hurts |
| 100 | -0.32% | hurts |
| 200 | -0.45% | hurts |

## Smaller adjustments

| Share of change | Base net / yr | Helps in | 25th pct net / yr |
|---:|---:|---:|---:|
| 0% ← recommended | +0.00% | 0% | +0.00% |
| 10% | +0.00% | 0% | -0.02% |
| 20% | -0.01% | 13% | -0.04% |
| 30% | -0.02% | 23% | -0.07% |
| 40% | -0.03% | 30% | -0.10% |
| 50% | -0.05% | 30% | -0.13% |
| 60% | -0.07% | 32% | -0.16% |
| 70% | -0.10% | 35% | -0.19% |
| 80% | -0.13% | 37% | -0.22% |
| 90% | -0.16% | 38% | -0.26% |
| 100% | -0.20% | 37% | -0.30% |

## Assumptions

- `mu_mode`: blend
- `blend_weight`: 0.5 (weight on history)
- `window`: recent_5y
- `risk_aversion`: 3.0 (gamma)
- `cost_bps`: 10.0 bps per dollar traded
- `horizon_years`: 3.0 years
- `return_shift`: 0.0 percentage points on the focus fund
- `neutral_band`: 0.1% a year

## Model

- `objective`: U(w) = w.mu - (gamma/2) * w' Sigma w  (mean-variance certainty equivalent, annual)
- `net_benefit`: U(proposed) - U(current) - cost_bps/1e4 * turnover / horizon_years
- `turnover`: sum of |w_proposed - w_current| (buys + sells)
- `covariance`: sample covariance of daily returns in the estimation window, x252
- `expected_returns`: historical mean x252, long-run assumptions from data/universe.json, or a blend of the two
- `classification`: helps if net > band, hurts if net < -band, otherwise neutral
- `scenario_grid`: every estimation window x focus-return shift [-2, -1, 0, 1, 2] pp x cost in {base, max(2*base, base+10bps)}
- `recommended_step`: the fraction of the proposed change (0-100% in 5% steps) with the best 25th-percentile net benefit across the grid; ties go to the smaller move; doing nothing scores 0
- `verdict_rules`:
  - HURTS: base net benefit below -band
  - NO_MEANINGFUL_BENEFIT: base net benefit within +/-band
  - ROBUST: base helps and helps in >= 75% of scenarios
  - FRAGILE: base helps and helps in 40-75% of scenarios
  - TOO_UNCERTAIN: base helps but < 40% of scenarios do

## Data

- Yahoo Finance daily adjusted closes via yfinance (backend/scripts/fetch_prices.py)
- 2007-07-27 to 2026-11-27 (4866 trading days)
- prices.csv sha256 `21995c74e425f31bc73a064ce652230c802862d3b1a11a9ea9c56e0f3525215a`
- universe.json sha256 `7c4a6137d3594a490424d173abbd4edc70265ac6b834615e067422605d3e31ca`
- expected-return assumptions: J.P. Morgan Asset Management, 2026 Long-Term Capital Market Assumptions, 30th edition, published 2025-10-20; estimates 2025-09-30; USD matrix pp. 82-83 and gold p. 60. https://am.jpmorgan.com/content/dam/jpm-am-aem/americas/us/en/institutional/insights/portfolio-insights/ltcma-full-report.pdf?countryCode=us&languageCode=en&roleCode=institutional#page=82

_Analytical estimates under the stated model and assumptions. Not a forecast and not personal financial advice._
