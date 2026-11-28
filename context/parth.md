# Branch `parth`: data, API, report, explanations, integration lead

**Last updated:** 2026-11-28 15:55 (branch head `254d3d3`)

## Last worked on
- Built the whole backend slice on `parth`:
  - price snapshot (Jul 2007 to 27 Nov 2026, 11 ETFs) + fingerprint
  - universe file
  - FastAPI with health / universe / audit / evaluate / map / validate / report.md
  - template explanations
  - reproducible decision report with a stable report ID
- Added a **stand-in engine** (`backend/hedgewise/standin/`) behind `hedgewise/engine.py` so the API returns real numbers now. Aha and Sunny take it over; see `docs/ENGINE_INTERFACE.md`.
- Two independent reviews found real bugs, all fixed with regression tests:
  - the step rule was too weak
  - past-date windows were duplicated
  - walk-forward had look-ahead via the 2026 assumptions
  - NaN gave 500s
  - the wrong focus was picked for "cut a fund"
  - the report ID didn't round-trip
  - typo'd fields were silently ignored

  **101 tests pass.**
- Real API samples are in `docs/api-samples/`. Contract bumped to **v1.1** to match the code exactly.
- Wrote the 3-day crunch plans for everyone in `docs/implementation/`.

## Status of my slice (PLAN.md §5)
- [x] Price fetch script (yfinance ≥ 0.2.60) + committed CSV snapshot + data fingerprint (SHA-256, date range)
- [x] Universe file format (ticker, name, group, expected_return, assumption source)
- [x] Sample API responses in `docs/api-samples/`
- [x] FastAPI app: health, universe, audit, evaluate, map, validate, report.md, with 422 error handling and CORS
- [x] Template explanations + grounding test
- [x] Decision report (JSON + Markdown) with reproducibility block and stable report ID
- [ ] Merge `parth` → main
- [ ] Integration 1 (Sun 29 Nov, 6 pm), feature freeze (Mon 30 Nov, 2 pm)
- [ ] Deck + demo rehearsal + backup video (Mon 30 Nov)

## Demo numbers (stand-in engine, placeholder return assumptions; will change when Sunny's cited numbers land)
- XLK 20% → 40% at defaults: net **−0.38%/yr**, verdict HURTS, action keep current.
- Break-even: XLK needs **≥ 14.2%/yr** (12.3% assumed), or risk aversion < 2.2.
- Helps in 1 of 6 windows and 27% of 60 scenarios.
- Walk-forward 2010–2026:

  | Strategy | CAGR | Volatility |
  |---|---|---|
  | Audited | 9.0% | 13.8% |
  | Do nothing | 13.5% | 16.1% |
  | Follow | 13.6% | 17.3% |

  Sunny is investigating the gap.

## Next up
- Merge `parth` into main, then everyone pulls main into their branch.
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
