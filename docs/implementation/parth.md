# Parth: implementation plan

**Slice:** data, API, report, explanations, integration lead. **Branch:** `parth`.

## Done (28 Nov)
- [x] `backend/scripts/fetch_prices.py` + committed `backend/data/prices.csv` (CSV from Jan 2007; usable data 26 Jul 2007, first return 27 Jul, to 27 Nov 2026; 11 funds)
- [x] Data fingerprint: SHA-256 of prices and universe, date range, source
- [x] `backend/data/universe.json` format and loader validation (Sunny replaces the placeholder numbers)
- [x] FastAPI: health, universe, audit, evaluate, map, validate, report.md. Readable 422s; CORS
- [x] `hedgewise/engine.py`, the single switch point between the API and the engine
- [x] Template explanations (six findings + summary), quoting only computed numbers
- [x] Decision report: JSON + Markdown, reproducibility block, deterministic report ID
- [x] `docs/api-samples/` generated from the live engine (`scripts/make_samples.py`)
- [x] Tests: data, engine contract, grounding, report reproducibility, API shape/errors (101 passing)
- [x] `docs/ENGINE_INTERFACE.md` and implementation plans for everyone

## Remaining

### Sat 28 Nov
1. ~~Merge `parth` → `main`~~ (done 28 Nov). Tell the group to pull main into their branches.
2. Make sure everyone has the backend running locally. Help with installs.

### Sun 29 Nov
3. **Code-review Aha's and Sunny's engine changes** as they land. The rule for any engine change: `pytest` stays green, and `test_engine_contract.py` is only edited with a written reason.
4. When their modules land:
   - review their import-line changes in `hedgewise/engine.py`; once everything is swapped, set `ENGINE_SOURCE = "team"`
   - run the tests
   - re-run `scripts/make_samples.py`
   - delete the replaced files in `standin/`
5. When Sunny's cited return numbers land in `universe.json`, re-run the samples and post the new demo numbers (break-even, net benefit, verdict) in the group chat. The deck uses them.
6. **Integration 1 (6 pm):** run the frontend against the live API and walk the whole demo script. File every bug in the owner's context file under "Needs from others".

### Mon 30 Nov
7. Fix API friction JP reports. Additive changes only; anything that renames a field needs a contract-version bump.
8. Draft the deck (≈ 8 slides):
   1. problem
   2. the question we answer
   3. live demo (placeholder)
   4. how the audit works: the five tests + the step rule
   5. what we found in history, with Sunny's honest results table
   6. reproducibility
   7. what we don't claim
   8. team
9. Feature freeze at 2 pm. Rehearse in the evening and record a backup demo video.

### Tue 1 Dec
10. Final merge, tag `v1.0`, present.

## Watch out for
- Any engine swap that changes demo numbers means the deck and script need the new numbers.
- Don't refresh `prices.csv` after Sunday.
- Stretch goal only (after freeze, only if everything is green): an LLM rephrasing of the findings. It's allowed only if `test_explain_report.py` still passes on the rephrased text.
