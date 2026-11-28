# Aha: implementation plan

**Slice:** the audit engine (objective, the five tests, break-evens, scenario grid, smaller steps, verdict, map). **Branch:** `aha`.

## Starting point
A complete stand-in engine already runs the API: `backend/hedgewise/standin/objective.py` and `standin/audit.py`. **Recommended path: adopt it, don't rewrite it.** With three days left, the most valuable thing is that someone on the team understands every line of the maths, can defend it to judges, and has tried to break it.

## Plan

### Sat 28 – Sun 29 Nov: own it
1. Pull main into `aha` and run the backend + tests (`backend/README.md`).
2. Read [PLAN.md §3](../PLAN.md#3-decisions-we-already-made-dont-relitigate-without-the-group), [ENGINE_INTERFACE.md](../ENGINE_INTERFACE.md), then `standin/objective.py` and `standin/audit.py` top to bottom.
3. Move the files to their real home:
   - `standin/objective.py` → `hedgewise/objective.py`
   - `standin/audit.py` → `hedgewise/audit.py`
   - fix the relative imports and repoint `hedgewise/engine.py`
   - leave the estimation/validation imports pointing at `standin/` until Sunny moves hers
   - Parth reviews the merge
4. **Verify by hand.** Work the demo case on paper or in a spreadsheet:
   - expected return and variance of both portfolios
   - U for each
   - the cost drag
   - net benefit, which should come out at about −0.38%/yr at the defaults
   - the XLK return break-even, which should come out at about 14.2%/yr

   If anything disagrees with the API, that's a bug. Tell Parth.
5. **Try to break it** and add a test for each case in `tests/test_engine_contract.py`:
   - [ ] a proposal that **reduces** the focus weight (direction "below")
   - [ ] a proposal that **lowers** variance (risk-aversion `helps_when` "above")
   - [ ] a proposal that increases two funds at once (focus = the bigger increase; is the explanation still fair?)
   - [ ] risk aversion 0.1 and 50
   - [ ] cost 0 and 1000 bps
   - [ ] a current portfolio that's 100% one fund
   - [ ] a user-chosen focus whose weight doesn't change (return break-even should be None)
   - [ ] a verdict/action combination that reads as contradictory in the summary (e.g. HURTS + smaller_change). Decide with Parth whether the wording needs a case

### Mon 30 Nov, before the 2 pm freeze
6. One improvement **only if** everything above is done. Pick one:
   - (a) show the risk-aversion break-even on the map's base point, or
   - (b) add `smallest_alpha_for_80pct` to the explanation when it exists.
7. Prepare to explain the step rule in two sentences on stage: *"We test every partial version of the change across 60 combinations of assumptions, and recommend the one with the best worst-quarter outcome. Doing nothing scores zero, so a change has to win in at least three out of four tested worlds."*

## Definition of done
- Engine files live outside `standin/`, `engine.py` points at them, and all tests pass.
- Your hand calculation matches the API to 2 decimal places (write it down in your context file).
- Every checkbox above has a test.

## Don't
- Change the objective, the grid or the verdict thresholds without the group. They're in the deck.
- Edit `test_engine_contract.py` assertions to make a test pass. Fix the code, or explain why the test was wrong.
