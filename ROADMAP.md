# Roadmap: status, open decisions and next steps

Last updated 2026-12-05. Every planned milestone is done: PlantSimCore (A-D), AmmoniaSim (1-14), UreaSim (0-9).
Releases: `plantsim-v0.4.0`, `ammsim-v0.3.0`, `ureasim-v0.2.0` (live mode, 2026-12-06). Each package's `docs/PLAN.md` keeps its own
milestone record and "Later" list; this file is the repo-wide view. Update it when an item is decided or done.

## 1. Live mode for an always-running site (decided: option B; done)

**Request.** `docs/requests/ProcessSimulator-live-mode.md`, from PlantMind (a separate repo that consumes this
one), 3 Dec 2026. PlantMind shows customers one plant that runs all the time; visitors see it as it is today,
with its history. This replaces the pinned "always current" decision of 2026-12-02: option B (live mode) is chosen;
option A (replay time shift) is dropped.

**Scope.**
1. A `live` command that steps the two-plant site (AmmoniaSim feeding UreaSim each minute) in real time,
   indefinitely, in one process, writing straight into a store.
2. A seedable, configurable fault generator: random faults (type, magnitude, onset ramp, duration, spacing),
   operator-action distractors and data artifacts (outages, stuck values, spikes).
3. Setpoint, mode and output changes accepted while running, with a log of who changed what and when.
4. An answer key in `key/` that grows as faults happen, isolated as today.
5. Restart safety: resume from saved plant state, with no gap or duplicate data.
6. History on day one: a backfill (default 6 months) run faster than real time, ending at the moment live mode
   starts and continuing from the same plant state. The first 7 days are normal. Faults, artifacts and actions run
   during the backfill, and the key covers it.

**Done when.** The site runs 7 days unattended with random faults, artifacts and actions; a setpoint change
while running visibly changes the response; a restart resumes cleanly; a fresh start gives 6 months of history
ending at "now" with 7 fault-free days first and a smooth join to live data; batch `generate` and `replay` are
unchanged.

**Settled (owner, 2026-12-05).**
- Speed: real time once caught up; faster only during the backfill and after a restart.
- Output: the SQLite store and `Historian`, plus a writer interface (PlantSimCore ADR 0009) other apps implement
  in their own repos (PlantMind writes TimescaleDB). No database code for other systems in this repo; the
  simulator works on its own.
- Fault rate: per unit, a 1-5 day fault after a quiet gap of 4 days on average (at least 1); no two faults at once
  in a unit, the two units independent; an operator-action distractor about every 2 days per unit; artifacts at
  the demo rates.
- Long runs and schedules: the live engine with `--until`, random or scripted events. No run-folder export for
  now; the store's layout is a documented contract (`tags` gains `instrument_class`).

**Status.** Built and tested (PlantSimCore `docs/PLAN.md`, Part E; guide `docs/live-mode.md`). The 6-month acceptance run
passes. Two fixes came out of it: surplus NH3 leaves by ship (UreaSim ADR 0014, new tag `UREA:FI-105`, which
consumers with a fixed tag list must add) and transmitters are recalibrated every 60 days (PlantSimCore ADR 0010). Upgrades keep a site's history:
`plantsim live --upgrade` (PlantSimCore ADR 0011), because PlantMind runs analytics on it; a plain restart with
changed code is refused.

## 2. Web app (decided 2026-12-08; in progress)

PlantSim is shown to customers as a product, so the Streamlit viewers are being replaced by a FastAPI service and a
React front end (PlantSimCore ADR 0012; mockup approved 2026-12-08, made-up customer Kestrel Bay Fertilizers,
Marrowfield Works). Done: API and front end for site stores (`plantsim serve`). Next: retire the Streamlit
viewers (PlantSimCore PLAN F3); open single-unit stores as one-unit sites.

## 3. Suggested next work (not started)

| Item | Why | Size |
|---|---|---|
| `plantsim score`: compare an agent's findings (a CSV like HistorianRCA's `submission_template.csv`) with the answer key: detection, onset-time error, root cause, false alarms (operator actions or artifacts reported as faults). | Makes agent evaluation repeatable and comparable. | Small-medium |
| Run an RCA agent on the coupled demo site store (without `key/`) and score it. | Shows which faults are findable, too subtle (biuret, lab-only) or too obvious, and whether the upstream makeup cut is blamed on urea. | Medium |
| MCP server over `Historian`; REST/streaming if several users need it. | Agent access without Python. | Medium |

## 4. Model backlog

- **AmmoniaSim** (`AmmoniaSim/docs/PLAN.md`, Later): more fault types (catalyst ageing, preheater fouling,
  compressor, analyzer faults); front end (reformer, shift, CO2 removal, methanator), which would also make the
  CO2 sent to urea a real stream instead of 0.25 x makeup H2.
- **UreaSim** (`UreaSim/docs/PLAN.md`, Later): stripper steam ratioed to load; biuret in the mass balance; reactor
  temperature rising along the reactor; two-stage evaporation; HP loop detail (inerts, passivation air, water
  stripping, hydrolysis); granulation/prilling; an exploration notebook like AmmoniaSim's.

## 5. Blocked on the owner

- Papers to replace UreaSim's three assumed reactor values: Meessen 2014 or [OJ24] (UreaSim ADR 0009,
  `docs/references.md`).
- An expert realism review of the datasets (waived, not performed; AmmoniaSim `docs/PLAN.md`).

## Picking up

Setup and commands: `README.md`, `AGENTS.md`. To see the coupled demo: generate both demo runs (README, "The
coupled demo"), then `plantsim site-replay sites/demo.yaml --db runs/site.sqlite` and the site viewer, from
`UreaSim/`.
