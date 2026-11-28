# HEDGEWISE backend

FastAPI service plus the audit engine. Python 3.11+.

## Run it

From `backend/`:
1. Create a virtualenv: `python3 -m venv .venv`
2. Install dependencies: `.venv/bin/pip install -r requirements.lock`. These are exact versions, so everyone gets the same numbers. `requirements.txt` holds the loose ranges; regenerate the lock with `pip freeze` only when you deliberately upgrade.
3. Start the API: `.venv/bin/uvicorn hedgewise.api:app --reload --port 8000`
4. Interactive docs: http://localhost:8000/docs
5. Run the tests: `.venv/bin/python -m pytest -q`

CI runs the same tests on every push and PR (`.github/workflows/backend-tests.yml`). Don't merge a red branch.

CORS allows `http://localhost:3000` by default. Set `HEDGEWISE_CORS` (comma-separated) for other origins.

## Layout

| Path | Owner | What |
|---|---|---|
| `data/prices.csv` | Parth | Committed daily adjusted-close snapshot, 2007 to the fetch date. **Don't edit by hand** |
| `data/universe.json` | Parth (format) / Sunny (numbers) | The 11 funds and their long-run expected returns |
| `scripts/fetch_prices.py` | Parth | Refreshes `prices.csv` via yfinance (needs ≥ 0.2.60) |
| `scripts/make_samples.py` | Parth | Regenerates `docs/api-samples/` from the live engine |
| `hedgewise/data.py` | Parth | Loads prices/universe, daily returns, data fingerprint |
| `hedgewise/engine.py` | Parth | **The single switch point.** The API and report import engine functions only from here |
| `hedgewise/standin/` | Aha / Sunny to replace | Working stand-in engine so everything runs end to end today |
| `hedgewise/explain.py` | Parth | Template explanations built from computed numbers |
| `hedgewise/report.py` | Parth | Reproducible decision report (JSON + Markdown), report ID |
| `hedgewise/api.py` | Parth | HTTP layer matching `docs/API_CONTRACT.md` |
| `tests/test_engine_contract.py` | everyone | The engine's maths contract. Must pass unchanged after any engine swap |
| `tests/test_explain_report.py` | Parth | Grounding tests: explanation text must quote the computed numbers |
| `tests/test_api.py`, `tests/test_data.py` | Parth | API shape, errors, data sanity |

## Swapping in the team's engine

1. Aha and Sunny build their modules (for example `hedgewise/audit.py`, `hedgewise/estimation.py`, `hedgewise/validation.py`) to the interface in [docs/ENGINE_INTERFACE.md](../docs/ENGINE_INTERFACE.md).
2. Each of them repoints **their own** import lines in `hedgewise/engine.py` on their branch. Parth sets `ENGINE_SOURCE = "team"` once all are swapped.
3. Run `pytest`. `test_engine_contract.py` must pass unchanged.
4. Re-run `scripts/make_samples.py` and commit the regenerated samples.
5. Delete the replaced files in `standin/`, but keep `standin/objective.py` until `standin/validation.py` (which imports it) is gone too.

## Refreshing data

Running `scripts/fetch_prices.py` changes every number in the app and every report ID. Only do it deliberately, then commit `prices.csv` and re-run `make_samples.py`. Don't refresh during the final days before the demo.
