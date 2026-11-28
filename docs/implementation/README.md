# Implementation plans: 3-day crunch (Sat 28 Nov to Tue 1 Dec)

The original timeline in [PLAN.md §6](../PLAN.md#6-timeline) slipped: as of 28 Nov nothing had been pushed except the plan. This is the replacement schedule.

**Where we are on 28 Nov:**
- The `parth` branch has a **working backend**: data snapshot, every API endpoint, explanations, reproducible report, 101 tests passing.
- The audit maths and validation behind it are a **stand-in** (`backend/hedgewise/standin/`) that Aha and Sunny now take over.
- Real sample responses are in `docs/api-samples/`, so JP can build the whole frontend against them today.

| Person | Plan | Critical path? |
|---|---|---|
| Parth | [parth.md](parth.md) | Merges, integration, deck, demo |
| Aha | [aha.md](aha.md) | Own and defend the audit maths |
| Sunny | [sunny.md](sunny.md) | **Return assumptions must be cited before the demo**; evaluation write-up |
| JP | [jp.md](jp.md) | **Yes. The frontend is the biggest remaining piece** |

## Shared schedule

| When | Milestone |
|---|---|
| **Sat 28 Nov, evening** | `parth` merged to main. Everyone pulls main into their branch and gets the backend running locally (backend/README.md) |
| **Sun 29 Nov, 6 pm: Integration 1** | JP's P0 sections work against the live API. Aha's and Sunny's engine changes merged. Cited assumptions in `universe.json` |
| **Mon 30 Nov, 2 pm: Feature freeze** | All P0 and P1 items done and merged. After this point it's bug fixes only |
| **Mon 30 Nov, evening** | Full rehearsal of the demo script (PLAN.md §8). Record a backup video |
| **Tue 1 Dec** | Final merge, tag `v1.0`, present |

## Rules for the crunch
- Pull main into your branch at least twice a day (`git merge origin/main`).
- Update `context/<you>.md` on main after every session. The protocol is in [CLAUDE.md](../../CLAUDE.md); it's how we know where everyone is.
- If you're blocked for more than 30 minutes, write it in your context file under **Blocked on** and message the group.
- Don't refresh `prices.csv` after Sunday. It changes every number in the deck.
