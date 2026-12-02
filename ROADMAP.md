# Roadmap: status, open decisions and next steps

Last updated 2026-12-02. Every planned milestone is done: PlantSimCore (A-D), AmmoniaSim (1-14), UreaSim (0-9).
Releases: `plantsim-v0.3.0`, `ammsim-v0.2.0`, `ureasim-v0.1.0`. Each package's `docs/PLAN.md` keeps its own
milestone record and "Later" list; this file is the repo-wide view. Update it when an item is decided or done.

## 1. Open decision: "always current" data (pinned)

**Today.** Data is made in batch: `<unit> generate` simulates a whole scenario (dates from its `start:`; the demos
start 2025-06-01, 30 days) into a run folder. `replay` / `plantsim site-replay` then stream that finished run into
the live SQLite store against a simulated clock (`--speed 1` real time, `600` = 10 min/s, `0` all at once). Viewers
and the `Historian` client see data only up to that clock. Nothing is simulated during replay; it ends with the run;
no one can interact; faults are all scripted in the scenario.

**Options.**
- **A. Replay time shift** (`--start now` on `replay`/`site-replay`, `--speed 1`): any existing run plays as if live
  from now. Small core change. Runs out at the end of the run (or loops, repeating the same faults).
- **B. Live mode** (a `live` command): plants step in real time indefinitely and write straight to the store; the
  two-plant site runs in one process (ammonia feeds urea each minute). Faults random (types, sizes, timing, plus
  artifacts) or from a relative-time scenario; the answer key grows in `key/` as faults happen. About one
  milestone. Recommended if data must stay current. Also enables operator/agent inputs later.

**Questions to settle first.**
1. Who consumes the data: a person watching, an agent acting in real time, or offline benchmarking (which wants
   fixed, repeatable runs)?
2. Faults scripted (repeatable, known key) or random (ongoing evaluation)?
3. Must anyone change setpoints while it runs (needs B)?
4. Must it look like a real plant system (OPC UA, a PI-like API) rather than SQLite? That changes the output
   layer, not the simulation.

## 2. Suggested next work (not started)

| Item | Why | Size |
|---|---|---|
| `plantsim score`: compare an agent's findings (a CSV like HistorianRCA's `submission_template.csv`) with the answer key: detection, onset-time error, root cause, false alarms (operator actions or artifacts reported as faults). | Makes agent evaluation repeatable and comparable. | Small-medium |
| Run an RCA agent on the coupled demo site store (without `key/`) and score it. | Shows which faults are findable, too subtle (biuret, lab-only) or too obvious, and whether the upstream makeup cut is blamed on urea. | Medium |
| MCP server over `Historian`; REST/streaming if several users need it. | Agent access without Python. | Medium |

## 3. Model backlog

- **AmmoniaSim** (`AmmoniaSim/docs/PLAN.md`, Later): more fault types (catalyst ageing, preheater fouling,
  compressor, analyzer faults); front end (reformer, shift, CO2 removal, methanator), which would also make the
  CO2 sent to urea a real stream instead of 0.25 x makeup H2.
- **UreaSim** (`UreaSim/docs/PLAN.md`, Later): stripper steam ratioed to load; biuret in the mass balance; reactor
  temperature rising along the reactor; two-stage evaporation; HP loop detail (inerts, passivation air, water
  stripping, hydrolysis); granulation/prilling; an exploration notebook like AmmoniaSim's.

## 4. Blocked on the owner

- Papers to replace UreaSim's three assumed reactor values: Meessen 2014 or [OJ24] (UreaSim ADR 0009,
  `docs/references.md`).
- An expert realism review of the datasets (waived, not performed; AmmoniaSim `docs/PLAN.md`).

## Picking up

Setup and commands: `README.md`, `AGENTS.md`. To see the coupled demo: generate both demo runs (README, "The
coupled demo"), then `plantsim site-replay sites/demo.yaml --db runs/site.sqlite` and the site viewer, from
`UreaSim/`.
