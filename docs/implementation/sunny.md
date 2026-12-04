# Sunny: implementation plan

**Slice:** estimation windows, long-run return assumptions, walk-forward validation, evaluation write-up, user testing. **Branch:** `sunny`.

## Starting point
Stand-ins already work: `backend/hedgewise/standin/estimation.py` and `standin/validation.py`. Adopt them, move them to `hedgewise/estimation.py` and `hedgewise/validation.py`, repoint **your** import lines in `engine.py`, and keep the tests green. Parth reviews. Once your `validation.py` is wired in, `standin/objective.py` can go too (it was only kept alive for the old validation import).

**Who edits `engine.py`:** Aha and Sunny each repoint **only their own import lines** in `hedgewise/engine.py` on their branch. Parth sets `ENGINE_SOURCE = "team"` once every module is swapped, and reviews each merge.

## Plan

### Sat 28 Nov: the one thing that blocks the demo
1. **Replace the placeholder expected returns** in `backend/data/universe.json`. Today they're team-chosen numbers, and judges will ask where they came from.
   - Use one published long-run capital-market-assumptions document for all 11 funds. Candidates: J.P. Morgan *Long-Term Capital Market Assumptions*, Vanguard's *Economic and Market Outlook*, BlackRock *Capital Market Assumptions*, Research Affiliates *Asset Allocation Interactive*.
   - **Set `return_type`** at the top of the file: `"geometric"` if the source quotes compound returns (most CMAs do), otherwise `"arithmetic"`. The engine converts geometric to arithmetic per window (μ + σ²/2). For XLK that's about +3.7 points, so getting it wrong moves the demo a lot.
   - Map each fund to the closest asset class in that document. Write the mapping down. Several funds won't match exactly (XLK, XLV, VNQ, GLD); say which proxy you used.
   - Use **nominal, USD** figures. Arithmetic or geometric are both fine as long as `return_type` says which.
   - Set `assumption_source` to the document title, edition and date. Update `_note`.
   - Tell Parth when this lands so he can regenerate the samples and update the deck numbers.
   - **Never invent a number.** If a fund has no reasonable proxy, say so in the group chat.
2. Move estimation + validation out of `standin/` (see Starting point).

### Sun 29 Nov
3. **Investigate the audited-vs-do-nothing gap.** On the demo portfolio, 2010-07 to 2026-11, with the stand-in:

   | Strategy | CAGR | Volatility | Max drawdown | Turnover |
   |---|---|---|---|---|
   **Already found and fixed (28 Nov review):** in 2010 the only distinct history window *was* the recommender's own 3-year lookback, so the "audit" just re-checked the optimiser against its own data. It approved a full move into GLD 60% / TLT 31% / VNQ 9% and then sat there for a decade. The audited strategy now only trades once all 6 distinct windows exist, which happens from **2018-07-27** (`audit_active_from` in the response). Report both versions in EVALUATION.md:

   | Strategy | CAGR | Volatility | Max drawdown | Turnover |
   |---|---|---|---|---|
   | Audited, before the fix (circular 2010 check) | 9.0% | 13.8% | −29.4% | 3.2 (5 trades) |
   | **Audited, current** | **12.1%** | **16.9%** | **−33.2%** | **1.8 (2 trades)** |
   | Do nothing | 13.5% | 16.1% | −28.7% | 0 |
   | Follow | 13.6% | 17.3% | −32.1% | 12.6 (17 trades) |

   **What's left to understand:**
   - The audit is only active for the last 8 of 16 years, so the honest sample is short. Say so.
   - Its one full move (α = 1.0, July 2020) is what drives the −33.2% drawdown. Look at `decisions` for that date: what did it buy, and why did all 6 windows agree?
   - On a 60/40 SPY/AGG start the picture is the same: audited 11.1% vs do-nothing 11.4%, with a worse drawdown. Then try these **disclosed** variants and record every result, not just the best one:
   - [ ] rebalance every 6 vs 12 vs 24 months
   - [ ] recommender lookback 1, 3 and 5 years
   - [ ] risk aversion 2, 3 and 5
   - (Don't bother varying mu_mode: validation uses history only by design, since cited 2026 numbers in past decisions would be look-ahead. It has no effect.)
   - [ ] a different starting portfolio (e.g. 60/40 SPY/AGG)
   - [ ] `min_audit_windows` 4, 5 and 6 (a `walk_forward` parameter). Disclose that 6 is the default because it matches the live audit, and that we chose it **after** finding the circular-check bug, not by tuning for return
   - [ ] covariance from weekly or monthly instead of daily returns. Daily returns have slightly negative autocorrelation, so daily × 252 runs higher. On the demo, monthly data softens HURTS to NO_MEANINGFUL_BENEFIT. Report the effect; don't switch silently

   The goal is to understand the gap, not to tune until audited wins. That would be overfitting, and we'd have to disclose it anyway.
4. **Extend** the no-look-ahead test (`test_walk_forward_shape_and_no_lookahead` already checks `data_through < date`) so it would fail if someone broke it. For example, perturb all returns *on and after* a rebalance date and assert that date's decision doesn't change.

### Mon 30 Nov, before the 2 pm freeze
5. Write `docs/EVALUATION.md`:
   - method (walk-forward, recommender, strategies, costs, no look-ahead)
   - the results table from step 3
   - what it shows: report the measured comparisons: audited trades/costs versus follow; do-nothing has zero trades; do not claim improved volatility or drawdown unless the recomputed results support it
   - limitations: one sample path, no taxes, a naive recommender, one objective
   - Keep it to one page. It becomes a slide.
6. **User testing, 3–5 people, ~10 minutes each.** Show the demo case, then ask:
   - "What is it telling you to do?"
   - "What would have to be true for the change to make sense?"
   - "What would make you trust this more?"

   Write the answers verbatim in `docs/USER_TESTING.md` and send the top 3 issues to JP and Parth before the freeze.

## Definition of done
- `universe.json` has cited numbers and a source line, and the samples are regenerated.
- Estimation + validation live outside `standin/`, and all tests pass, including your new no-look-ahead test.
- EVALUATION.md and USER_TESTING.md are on main.
