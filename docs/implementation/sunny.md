# Sunny: implementation plan

**Slice:** estimation windows, long-run return assumptions, walk-forward validation, evaluation write-up, user testing. **Branch:** `sunny`.

## Starting point
Stand-ins already work: `backend/hedgewise/standin/estimation.py` and `standin/validation.py`. Adopt them, move them to `hedgewise/estimation.py` and `hedgewise/validation.py`, repoint `engine.py`, and keep the tests green. Parth reviews.

## Plan

### Sat 28 Nov: the one thing that blocks the demo
1. **Replace the placeholder expected returns** in `backend/data/universe.json`. Today they're team-chosen numbers, and judges will ask where they came from.
   - Use one published long-run capital-market-assumptions document for all 11 funds. Candidates: J.P. Morgan *Long-Term Capital Market Assumptions*, Vanguard's *Economic and Market Outlook*, BlackRock *Capital Market Assumptions*, Research Affiliates *Asset Allocation Interactive*.
   - Map each fund to the closest asset class in that document. Write the mapping down. Several funds won't match exactly (XLK, XLV, VNQ, GLD); say which proxy you used.
   - Use the document's **arithmetic, nominal, USD** figures if it offers a choice. If it only gives geometric returns, say so in `_note`. That's a known approximation.
   - Set `assumption_source` to the document title, edition and date. Update `_note`.
   - Tell Parth when this lands so he can regenerate the samples and update the deck numbers.
   - **Never invent a number.** If a fund has no reasonable proxy, say so in the group chat.
2. Move estimation + validation out of `standin/` (see Starting point).

### Sun 29 Nov
3. **Investigate the audited-vs-do-nothing gap.** On the demo portfolio, 2010-07 to 2026-11, with the stand-in:

   | Strategy | CAGR | Volatility | Max drawdown | Turnover |
   |---|---|---|---|---|
   | Audited | 9.0% | 13.8% | −29.4% | 3.2 (5 trades) |
   | Do nothing | 13.5% | 16.1% | −28.7% | 0 |
   | Follow | 13.6% | 17.3% | −32.1% | 12.6 (17 trades) |

   **Lead to chase first:** the audited path's only *full* move (α = 1.0) is the very first rebalance, in July 2010. After that, almost every step is 0–0.5. Check what the 2010 recommendation was (`decisions[0].recommended`). If it was mostly bonds or gold just before a decade of equity gains, that single move may explain most of the gap. Also look at the other decisions: where did the audited path move, and was it into bonds right before equities rallied? Then try these **disclosed** variants and record every result, not just the best one:
   - [ ] rebalance every 6 vs 12 vs 24 months
   - [ ] recommender lookback 1, 3 and 5 years
   - [ ] risk aversion 2, 3 and 5
   - [ ] mu_mode `assumptions` vs `blend` (with your cited numbers)
   - [ ] a different starting portfolio (e.g. 60/40 SPY/AGG)

   The goal is to understand the gap, not to tune until audited wins. That would be overfitting, and we'd have to disclose it anyway.
4. Add a **no-look-ahead test** that would fail if someone broke it. For example, perturb all returns *on and after* a rebalance date and assert that date's decision doesn't change.

### Mon 30 Nov, before the 2 pm freeze
5. Write `docs/EVALUATION.md`:
   - method (walk-forward, recommender, strategies, costs, no look-ahead)
   - the results table from step 3
   - what it shows: the audit cuts turnover, costs, volatility and drawdown, and in this sample gave up return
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
