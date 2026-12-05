# Branch `aha`: audit engine

**Last updated:** 2026-12-01 09:28 CST

## Last worked on

- Adopted the audit and objective as `hedgewise/audit.py` and `hedgewise/objective.py` and wired the engine to both. Kept the stand-in objective for Sunny's current validation import. Branch head `e93a1eb`.
- Derived the exact quadratic for each trade path and reused the per-window projections across the 60 scenarios and assumption map. Median local HTTP timings over nine warm requests went from 277 to 24 ms for the demo audit and from 557 to 9 ms for a 2,500-cell map.
- Added 26 contract checks. All 132 tests pass locally with the pinned dependencies. Coverage includes both return-break-even directions, falling variance, two increased funds, extreme cost and risk aversion, single-fund portfolios, an unchanged focus, and a full move that overshoots a helpful partial move.
- Regenerated the demo responses in a scratch directory and checked the published samples. Values agree to floating-point precision, and the report ID agrees exactly.

## Status of my slice (PLAN.md §5)

- [x] Input normalisation, target-weight helper, focus selection and input validation
- [x] Objective, trading costs and helps/neutral/hurts classification
- [x] Base case versus keeping the current allocation
- [x] Four closed-form break-evens with plug-back tests
- [x] Estimation-window test, return curve and trading-cost test
- [x] 60-scenario grid, smaller adjustments, recommended step, verdict and action
- [x] Assumption map checked against point evaluations for all 15 axis pairs
- [x] Demo case recomputed independently from the checked-in prices and return assumptions

## Demo hand check

For the default 20% → 40% XLK proposal, the recent five-year window contains 1,255 observations.

| Quantity | Current | Proposed |
|---|---:|---:|
| Expected annual return | 8.11677% | 9.16455% |
| Annual variance (decimal returns squared) | 0.02031151 | 0.02975552 |
| Annual volatility | 14.25184% | 17.24979% |
| Annual mean-variance utility | 5.07004% | 4.70122% |

- The gross utility change is −0.36882 percentage points per year. The one-off cost is 0.04000% at 40% two-way turnover, or 0.01333% per year over three years. Net benefit is **−0.38216% per year**.
- The default assumed XLK return is 12.30789%. A 20-point allocation increase requires an extra 1.91078 percentage points of expected XLK return to break even at **14.21867% per year**. The neutral band raises the cutoff for “helps” to **14.71867% per year**.
- The demo verdict is `HURTS` with action `keep_current`. The independent calculations agree with the live API within 1e-14 in annual decimal units.

## Next up

- @Parth reviews and merges the engine changes.

## Blocked on

- Code integration on `main` awaits Parth's review.

## Needs from others

- @Parth: Review the branch and retain the current `ENGINE_SOURCE` value until Sunny's modules land. For proposals that change several holdings, the report's base-case sentence could name the full allocation change and mention the focus fund separately.
- @Sunny: Keep the stand-in objective while the current validation module imports it. Use the top-level objective when moving validation.

## Log

- 2026-11-17: Repo planned and branches created. No code.
- 2026-12-01: Adopted the engine, sped up stress evaluation, verified the demo independently, and passed 132 tests.
