# JP: implementation plan

**Slice:** the frontend. **Branch:** `jp`. **This is the critical path.** Nothing exists yet, and the demo is the frontend.

## Inputs you already have
- Real responses for every endpoint: `docs/api-samples/*.json` and `report.md`. Build against these first, then switch to the live API.
- Field-by-field contract: [docs/API_CONTRACT.md](../API_CONTRACT.md). **Units:** inputs are in human units (bps, pp, %). Outputs are annual decimals (0.01 = 1%/yr), and weights are fractions.
- To run the live API, see `backend/README.md` (port 8000; CORS already allows localhost:3000).

## Setup (Sat 28 Nov, about 1 hour)
1. `npx create-next-app@latest frontend` with TypeScript, Tailwind, App Router, ESLint, no `src/` folder. Then `npm i recharts`.
2. `frontend/lib/types.ts`: types copied from the sample JSON.
3. `frontend/lib/api.ts`:
   - one function per endpoint
   - base URL from `NEXT_PUBLIC_API_URL`, defaulting to `http://localhost:8000`
   - an error helper that handles both 422 shapes (`detail` as a string, or as a list of `{loc, msg}`)
   - a `USE_SAMPLES` toggle that reads `docs/api-samples` copies from `frontend/public/samples/`, so you can work offline
4. `frontend/lib/format.ts`: `pct(decimal, digits, signed)`, `bps`, `weight`. Use these everywhere so units never drift.
5. One component file per section in `frontend/components/`, composed in `app/page.tsx`. Shared state lives at page level:
   - holdings
   - change or proposed allocation
   - assumptions
   - last audit response

## Sections, in priority order

### P0: must work by Integration 1 (Sun 6 pm)
1. **`SetupPanel`**
   - holdings rows: ticker select from `/api/universe` assets, dollar input, remove button, "add fund"
   - the proposal: "set [fund] to [x]%", or a full allocation, as a toggle
   - prefill from `universe.demo` and show `demo.story` as the scenario line
   - a **Run audit** button
2. **`VerdictPanel`**
   - `verdict.code` as a badge: HURTS, NO_MEANINGFUL_BENEFIT, ROBUST, FRAGILE or TOO_UNCERTAIN
   - `verdict.headline` and `explanation.summary`
   - `action.kind` in plain words
   - a current / proposed / recommended weight comparison (grouped bars or a table) from `portfolios`
3. **`BreakingPoint`** (the hero, so spend the most care here)
   - Sliders:
     - focus expected return: the label shows the *absolute* return, **`result.focus_expected_return` from the evaluate response** (it already includes the shift; don't add it again). The request sends `return_shift` in pp; range −5 to +5 pp
     - cost: 0–200 bps
     - risk aversion: 0.5–10
     - horizon: 0.5–10 years
   - Selects: window (`universe.windows`) and mu_mode
   - On change, call `/api/evaluate`: debounce about 150 ms and abort the previous request with an AbortController
   - Show `result.net_benefit` as a big signed % per year, coloured by `result.outcome`
   - Show the live sentence: for direction "above", *"Below {required_focus_return}%/yr for {focus}, the change no longer improves the objective."* For "below", flip it to "Above …"
   - Draw **two** marks on the return slider: break-even (`required_focus_return`, net = 0) and "helps" (`required_focus_return_to_help`, net = +band). Shade between them as the neutral zone. On the demo that's 14.2% and 14.7%. Both are decimals, so format them with `pct()`. Use the base audit's values (shift 0) for the marks so they don't move while the slider does
   - Add a "Re-run full audit with these settings" button

### P1: done by feature freeze (Mon 2 pm)
4. **`AssumptionMap`**
   - `/api/map` with x/y axis selects (`universe.map_axes`)
   - CSS-grid heatmap: hue from `outcome`, intensity from |net_benefit|
   - mark the cell nearest `base_point`, and show `counts`
   - under the map, print `model` and the key assumptions (*"Map from: {model}; window …; γ …"*)
5. **`TestsPanel`**
   - windows: horizontal bars of `windows[].net_benefit`, base marked
   - return curve: line of `return_curve`, with a zero line and the break-even marked
   - costs: a small table
   - smaller steps: net benefit + hit rate vs `alpha`, with `recommended_alpha` marked
6. **`ReportPanel`**
   - all `explanation.findings` (title + text)
   - the reproducibility block: report_id, engine, data range, sha256, assumptions, model
   - buttons: download Markdown (`/api/report.md`) and JSON (the audit response)

### P2: if there's time before the freeze
7. **`HistoryCheck`**
   - a button that calls `/api/validate` (about 2 s; show a spinner)
   - Recharts lines for the 3 strategies' `curve`, plus a metrics table: CAGR, volatility, max drawdown, turnover, total cost, trades, instability
   - show `recommender` and `notes` verbatim
   - **Be honest:** audited currently has a lower CAGR than do-nothing. Don't hide it or spin it.

## Design
- It should read like a calm, credible audit report you can interact with, not a trading dashboard.
- Restrained palette with one accent. A serif for headings and a clean sans for body works well.
- **Helps / neutral / hurts** colours must be colourblind-safe (e.g. blue / grey / orange, not green / red) and always paired with the word, never colour alone.
- Every section needs loading, error (show `detail`) and empty states.
- Check it at 1280 px and at 390 px wide.
- The disclaimer from `reproducibility.disclaimer` goes in the footer.

## Definition of done
- `npm run build` and `npm run lint` are clean.
- The whole demo script (PLAN.md §8) runs in a browser against the live API without opening devtools.
- `frontend/README.md` explains how to run it and the env var.
