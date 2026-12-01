# Branch `parth`: data, API, report, explanations, integration lead

**Last updated:** 2026-11-28 16:30 (branch head `538ff33`, merged to main)

## Last worked on
- **Debugging round.** Two more independent reviews: an end-to-end correctness pass and a docs-vs-code pass with a fresh clone. Fixed, all with tests (**106 passing**):
  - **Walk-forward circular check.** In 2010 the audit's only window was the recommender's own lookback, so it approved a 60% gold move. The audit now trades only once all 6 distinct windows exist (from 2018-07-27). Audited CAGR went from 9.0% to **12.1%**, against do nothing 13.5% and follow 13.6%. It's still not a win, and its drawdown is worse (−33.2%). Both versions are recorded for Sunny's EVALUATION.md.
  - **New `required_focus_return_to_help`.** The demo slider has a neutral zone between break-even 14.2% and "helps" at 14.7%; JP marks both. Contract bumped to **v1.2** (additive).
  - **`return_type` in universe.json:** geometric CMAs get converted (μ + σ²/2). The explanations now say "average return", because XLK's actual CAGR is already above 14.2%.
  - **Curve endpoints:** the walk-forward curve now starts at 1.0 and ends on the last trading day.
  - **Daily-covariance sensitivity disclosed.** On the demo, monthly data softens HURTS to NO_MEANINGFUL_BENEFIT.
- **Verified clean:**
  - data quality: no gaps except Hurricane Sandy, no fake 0% days, outliers are real events, dividend-adjusted (SPY 10.6%/yr)
  - an independent buy-and-hold matches the engine to 1e-13
  - no cache mutation under 40 parallel requests
  - a fresh clone + README setup works as written
- **Added CI** (GitHub Actions runs pytest on every push and PR) and a pinned `requirements.lock`.
- **Fixed misleading docs:**
  - don't delete `standin/objective.py` early
  - who edits `engine.py`
  - JP's slider formula double-counted the shift
  - the demo script now expects the neutral zone
  - PLAN §4 and §6 marked superseded
  - CLAUDE.md now points to the implementation plans

## Status of my slice (PLAN.md §5)
- [x] Price fetch script (yfinance ≥ 0.2.60) + committed CSV snapshot + data fingerprint (SHA-256, date range)
- [x] Universe file format (ticker, name, group, expected_return, assumption source)
- [x] Sample API responses in `docs/api-samples/`
- [x] FastAPI app: health, universe, audit, evaluate, map, validate, report.md, with 422 error handling and CORS
- [x] Template explanations + grounding test
- [x] Decision report (JSON + Markdown) with reproducibility block and stable report ID
- [x] Merge `parth` → main (done twice on 28 Nov)
- [x] CI + pinned dependencies
- [ ] Integration 1 (Sun 29 Nov, 6 pm), feature freeze (Mon 30 Nov, 2 pm)
- [ ] Deck + demo rehearsal + backup video (Mon 30 Nov)

## Demo numbers (stand-in engine, placeholder return assumptions; will change when Sunny's cited numbers land)
- XLK 20% → 40% at defaults: net **−0.38%/yr**, verdict HURTS, action keep current.
- **Break-even:** XLK needs an **average return ≥ 14.2%/yr** (12.3% assumed). It reads "helps" from **14.7%/yr**, or with risk aversion < 2.2.
- Helps in 1 of 6 windows and 27% of 60 scenarios.
- **Walk-forward 2010–2026** (the audit is active from 2018-07-27):

  | Strategy | CAGR | Volatility | Max drawdown |
  |---|---|---|---|
  | Audited | 12.1% | 16.9% | −33.2% |
  | Do nothing | 13.5% | 16.1% | −28.7% |
  | Follow | 13.6% | 17.3% | −32.1% |

- **Sensitivity:** with monthly instead of daily covariance, the demo verdict softens to NO_MEANINGFUL_BENEFIT. This is disclosed.

## Next up
- Everyone pulls main into their branch (`git fetch origin && git merge origin/main`).
- Review Aha's and Sunny's engine moves; swap `engine.py` imports when they land.

## Blocked on
- Nothing.

## Needs from others
- @JP: start the frontend now against `docs/api-samples/` (plan: `docs/implementation/jp.md`). This is the critical path.
- @Sunny: cited expected returns in `backend/data/universe.json` **today**. Ping me so I can regenerate the samples and the demo numbers.
- @Aha: move `standin/objective.py` and `standin/audit.py` into `hedgewise/`, hand-check the demo numbers (`docs/implementation/aha.md`).

## Log
- 2026-11-17: Repo planned and branches created. No code.
- 2026-11-28: Backend slice done on `parth` (6 commits, 101 tests). Stand-in engine, samples, contract v1.1, crunch plans.
- 2026-11-28 16:30: Debugging round (2 reviews): walk-forward circular-check fix, helps threshold, geometric CMAs, CI, doc fixes. 106 tests. Merged to main.
