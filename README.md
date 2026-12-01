# HEDGEWISE

**HEDGEWISE helps investors challenge a proposed portfolio change. It shows the assumptions that support it, finds where it stops making sense, and compares smaller adjustments with doing nothing.**

The core question: *"Does this proposed change still make sense if the assumptions behind it are slightly wrong?"*

**Status (28 Nov):** the backend runs end to end (see [backend/README.md](backend/README.md)). The frontend isn't started yet. The 3-day plan for each person is in [docs/implementation/](docs/implementation/README.md).

Start here:

| File | What it's for |
|---|---|
| [docs/CONCEPT.md](docs/CONCEPT.md) | The product: what it does, what makes it different, what it won't claim |
| [docs/PLAN.md](docs/PLAN.md) | Architecture, the math we agreed on, who owns what, the demo, risks (its timeline is superseded by docs/implementation/) |
| [docs/API_CONTRACT.md](docs/API_CONTRACT.md) | The shared contract between backend and frontend |
| [docs/ENGINE_INTERFACE.md](docs/ENGINE_INTERFACE.md) | What the engine must export so Aha's and Sunny's modules can replace the stand-in |
| [docs/implementation/](docs/implementation/README.md) | **Per-person implementation plans for the 3-day crunch** |
| [docs/api-samples/](docs/api-samples/) | Real API responses for the demo case. JP builds against these |
| [CLAUDE.md](CLAUDE.md) | Rules for every coding agent (and human) working in this repo, including the context protocol |
| [context/](context/) | **What each branch last worked on.** One file per person, kept up to date on `main` |

## Branches

| Branch | Owner | Area |
|---|---|---|
| `main` | everyone | Integration branch. Holds the plan and the `context/` files |
| `parth` | Parth | Data layer, API, decision report, explanations, integration |
| `aha` | Aha | Audit engine: the objective, the five tests, break-even points, verdict |
| `sunny` | Sunny | Historical validation (walk-forward), estimation windows, sourcing return assumptions, evaluation write-up |
| `jp` | JP | Frontend: setup flow, live "breaking point" sliders, assumption map, report view |

Each person works on their own branch. Before you stop, update `context/<your-branch>.md` **on main**; [CLAUDE.md](CLAUDE.md) explains how. Anyone (or any agent) can then read `main` and see where all four branches stand.

_HEDGEWISE is a decision-support project. Its outputs are analytical estimates under disclosed assumptions, not forecasts or personal financial advice._
