# Evaluation: historical decision audit

Reproduced December 3, 2026. **Auditing reduced trading, but did not improve baseline return or drawdown.**

## Method

Frozen adjusted-close data; demo start SPY/XLK/VEA/AGG/GLD = 40/20/10/25/5. Annual decisions use strictly prior data; the recommender maximizes historical mean–variance utility over three years, long-only, with a 60% fund cap and risk aversion 3. Costs are 10 bps times buys plus sells, charged before the next return. Weights drift between decisions. Do-nothing never trades; follow takes the full recommendation; audited maximizes the 25th-percentile benefit across historical windows and stress scenarios, requiring it to clear 0.10%/year. Validation uses 10% steps and three return shifts; live audit uses 5% steps and five shifts.

## Baseline: July 27, 2010–November 27, 2026

| Strategy | CAGR | Volatility | Max drawdown | Turnover | Cost sum | Trades | Return/risk | Instability | Final $1 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| do_nothing | 13.47% | 16.09% | -28.67% | 0.00 | 0.000% | 0 | 0.837 | 0.000 | 7.856 |
| follow | 13.59% | 17.30% | -32.12% | 12.64 | 1.264% | 17 | 0.785 | 0.702 | 7.991 |
| audited | 12.09% | 16.87% | -33.23% | 1.77 | 0.177% | 2 | 0.717 | 0.180 | 6.440 |

Cost sum adds fractions of wealth at each trade, not a fraction of initial capital. Instability is mean two-way change between successive target allocations. Return/risk is CAGR/volatility, not a Sharpe ratio. Annualization uses 252 observations/year.

The audit becomes active only July 27, 2018, when six distinct windows exist. The earlier circular-check version was reported in the November 28 plan at 9.0% CAGR, 13.8% volatility, −29.4% drawdown and 3.2 turnover (5 trades); these are **archived review figures, not a rerun here**. The six-window rule was selected after finding that bug, not by optimizing returns.

On July 27, 2020, the audit approved 58.14% XLK / 41.86% TLT. All 36 scenarios helped; the full step had the best 25th percentile, 3.49%/year. Historical agreement did not protect against subsequent joint losses: the audited peak-to-trough decline (December 27, 2021–October 14, 2022) was −33.23%, with −24.22 percentage points from XLK and −9.01 from TLT. An independent dollar-holdings replay verifies the attribution and final wealth. See [decision evidence](evidence/july_2020.json).

## All declared variants

One factor at a time; no winning parameters substituted into production. CAGR columns are do-nothing / follow / audited. Full risk, cost, turnover, instability, dates and curves for **every strategy** are in [summary.csv](evidence/summary.csv) and the per-variant JSON files.

| Variant | CAGR: hold / follow / audit | Audited volatility | Audited drawdown | Audited trades |
|---|---|---:|---:|---:|
| baseline | 13.47% / 13.59% / 12.09% | 16.87% | -33.23% | 2 |
| rebalance_months_6 | 13.47% / 12.96% / 12.98% | 17.05% | -31.57% | 3 |
| rebalance_months_24 | 13.47% / 13.01% / 12.17% | 16.99% | -33.23% | 2 |
| lookback_years_1 | 11.85% / 10.31% / 10.28% | 15.51% | -31.74% | 1 |
| lookback_years_5 | 13.58% / 12.21% / 13.80% | 18.10% | -30.83% | 3 |
| min_audit_windows_4 | 13.47% / 13.59% / 12.79% | 15.61% | -27.57% | 4 |
| min_audit_windows_5 | 13.47% / 13.59% / 13.29% | 15.54% | -28.70% | 3 |
| covariance_frequency_weekly | 13.47% / 13.96% / 12.68% | 17.87% | -33.24% | 3 |
| covariance_frequency_monthly | 13.47% / 13.92% / 13.01% | 18.04% | -33.25% | 3 |
| risk_aversion_2 | 13.47% / 13.98% / 12.74% | 18.32% | -33.14% | 3 |
| risk_aversion_5 | 13.47% / 12.25% / 11.51% | 15.78% | -32.68% | 2 |
| start_60_40 | 11.36% / 13.59% / 11.06% | 15.85% | -33.23% | 2 |

Lookbacks of 1 and 5 years start in 2008 and 2012 respectively; their CAGRs are not same-period comparisons with the baseline. Weekly/monthly covariance uses compounded complete periods, excluding partial edge bins; expected means stay daily.

## Limits and reproduction

One realized sample path, overlapping historical windows, a naive recommender, a single objective, no taxes, fixed trading costs, and hindsight-selected safeguards. The active audit sample is only about eight years. Lower trading is not evidence of better returns or lower risk. ETF assumption proxies and horizon mismatch are documented in [RETURN_ASSUMPTIONS.md](RETURN_ASSUMPTIONS.md); validation is history-only. Real [user testing](USER_TESTING.md) remains pending.

From `backend/`, run `.venv/bin/python scripts/evaluate.py --output ../docs/evidence` and `.venv/bin/python -m pytest -q`. The [manifest](evidence/manifest.json) records all attempts, data/code hashes and dependency versions. The future-return perturbation test changes prices on/after an active rebalance and proves that decision remains identical.
