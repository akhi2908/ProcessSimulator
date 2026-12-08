# Architecture

## Core and units
```mermaid
flowchart LR
    subgraph CORE["plantsim (PlantSimCore)"]
        UNITIF[unit.Unit<br/>interface]
        TAGS[tags.Tag, loop_tags]
        CTL[control.PI, Valve]
        INST[instruments.InstrumentBank<br/>classes incl. analyzer, lab]
        DIST[disturbances.OU]
        SCN[scenario.run<br/>faults, actions, answer key]
        HIST[historian<br/>artifacts, compress, grid,<br/>replay, Historian client]
        DESC[describe.build]
        CLI[cli.make_cli]
        SITE[site: site-replay<br/>units merged, tags prefixed]
        LIVE[live: LiveSite<br/>backfill, catch-up, real time,<br/>checkpoint, inbox, writer]
        FG[faultgen.Generator<br/>random and scripted events]
        APP[app.viewer, app.site_viewer,<br/>app.dcs, app.pid]
        API[api: FastAPI<br/>plantsim serve]
    end
    subgraph AMM["AmmoniaSim (ammsim)"]
        AU[unit.UNIT] --> AP[plant.Plant<br/>loop, converter, thermo]
        AL[app layouts<br/>pid.py, dcs.py]
    end
    subgraph URE["UreaSim (ureasim)"]
        UU[unit.UNIT]
        UL[app layouts<br/>pid.py, dcs.py]
    end
    AU -.implements.-> UNITIF
    UU -.implements.-> UNITIF
    AP --> CTL & INST & DIST & TAGS
    CLI --> SCN --> AU
    CLI --> HIST
    CLI --> DESC
    SCN --> KEY[(run/key/answer_key.json)]
    HIST --> PQ[(run/historian.parquet)]
    HIST --> DB[(live.sqlite)]
    DB --> HC[Historian client] --> AG[agents]
    HC --> APP
    AL --> APP
    UL --> APP
    PQ --> SITE --> SDB[(site.sqlite<br/>AMM:..., UREA:...)] --> HC
    FG --> LIVE
    LIVE -->|step, feed, streams| AU & UU
    LIVE -->|SQLiteWriter| LDB[(live site.sqlite<br/>points, snapshot, journal)] --> HC
    HC --> API -->|JSON, SVG, HTML| WEB[web/: React app<br/>Trends, P&ID, DCS, Setpoint change, Tags, Physics]
    AL & UL --> API
    WEB -->|POST /api/commands| API -->|live.submit| INBOX[(commands.sqlite)]
    LIVE -.consumer writer.-> EXT[(consumer's store)]
    INBOX[(commands.sqlite)] --> LIVE
    LIVE --> LKEY[(key/answer_key.json,<br/>state/checkpoint.pkl, code.json,<br/>last_values.json)]
    LKEY -.upgrade: key, last values.-> LIVE
```

## The unit contract (`plantsim.unit.Unit`)
- `name` (CLI program), `title`, `tags` (list of `Tag`, the order of every measured vector), `faults`
  (type -> `default`, `units`, `cause`, `evidence`), `dt` (scan, s), `make_plant(seed, start_hour_local)`,
  `describe()`.
- Downstream units: a scenario with `upstream: <run folder>` (relative to the scenario file) makes the core call
  `make_plant(seed, start_hour_local, streams=df)`, where `df` is the upstream run's `key/site_streams.parquet`
  checked to cover the scenario (one row per minute from its start). The answer key then records `upstream`:
  the upstream scenario, seed and the SHA-256 of the streams file.
- The plant: `step() -> np.ndarray` measured values in `tags` order; `set(tag, value)` for operator entries
  (`X.SP`, `X.MODE`, `X.OP` in MAN); `apply_faults([(type, magnitude)])`, called before every step with each
  scenario fault's current magnitude (0 outside its window).
- Live mode: fault types the generator may draw carry `live=dict(magnitude, ramp_hours, days)` ranges;
  `Unit.actions` lists distractor actions (setpoint steps reverted after hours, spells in MAN); an upstream plant has
  `streams()`, a downstream plant `feed(row)` (the upstream row for the current minute, before the step).
- Determinism: the plant owns its RNG (seeded from the scenario); the core draws artifact randomness from a
  separate generator (seed + 1).

## Run folder (written by `make_cli(unit)` `generate`)
```
historian.parquet       long format: tag, timestamp (UTC), value (float32), quality (0 good, 1 uncertain, 2 bad)
historian_60s.parquet   1-minute grid, one column per tag
tags.csv
PROCESS_DESCRIPTION.md
key/answer_key.json     faults, operator actions, artifacts; never written to the live store
live.sqlite             created by `replay`
```

## Where the answer key lives and why
Only in `key/`. The replay store holds points, tags and the clock; the `Historian` client opens it read-only and
caps every read at `now()`. Agents get the run folder without `key/`, or only the store.

## Versioning
Semver. Units declare `plantsim>=0.4,<0.5` and use the core from the same checkout (ADR 0007). An interface
change bumps the minor version and updates every unit in the same commit; `scripts/test_units.sh` must pass before a core commit.

## Site historian (ADR 0006)
`plantsim.site.replay(site.yaml, db)` reads each unit's `historian.parquet`, `tags.csv` and
`PROCESS_DESCRIPTION.md` (never `key/`), prefixes tag, loop and DCS node names with the unit prefix and streams
everything into one store through `historian.replay_site`. Single-unit `replay(run, db)` is
`replay_site([("", run)], db)`, unchanged. `Historian.site()` returns the site record (name; per unit prefix, title,
app folder, description) or None. `app/site_viewer.py` loads each unit's `app/dcs.py` and `app/pid.py` by path and
gives them the unit's values with the prefix removed. For a live store (`Historian.phase()` not None) it adds the
phase and a Setpoint change view: an operator entry form (`live.submit` into the folder's commands.sqlite), the
commands and the journal.

## Web app (ADR 0012)
`plantsim serve site.sqlite [--port 8000]` runs `plantsim.api.create_app(db, web_dir)`: a FastAPI service over one
`Historian` client (one lock around it) that also serves the built front end (`web/dist`). Site stores only.
Endpoints (times in UTC epoch ms): `GET /api/site` (name, phase, now, start, units), `/api/tags`, `/api/latest`,
`/api/query?tag&start&end&max_points` (stored points plus the one before `start` from `Historian.before`, so a line
enters the window; past `max_points`, the mean of good values per time bucket), `/api/events`, `/api/journal`,
`/api/commands`, `/api/units/{prefix}/pid` (SVG), `/dcs` (HTML), `/physics` (markdown); `POST /api/commands`
(live sites only; SP, MODE or OP tags; `live.submit`). The front end (`web/`, React + TypeScript + uPlot) polls
every 2 s; customer branding and key-value tiles are in `web/src/brand.ts`.

## Live mode (ADR 0008, 0009)
`plantsim.live.LiveSite(live.yaml, out)` builds one plant per unit (seeds from the site seed), upstream units first.
Each scan: commands from the inbox (phase `live` only, or replayed after a restart), the unit's `faultgen.Generator`
events (faults, distractor actions, outages, stuck readings, spikes), `apply_faults`, `streams()` of an upstream plant
each minute and `feed(row)` of its downstream plant, `step()`, then artifacts on the measured row. Rows are compressed
in blocks by `historian.StreamCompressor` (the same points as batch `compress`, one row late) and handed to a writer
(`open`, `write`, `rollback`, `close`; `SQLiteWriter` is the store the `Historian` client reads; the snapshot table
holds each tag's latest value). Blocks are one hour while backfilling or catching up, one scan when live. The engine
pickles its state (plants, generators, compressors, artifact windows, pending journal entries) to
`state/checkpoint.pkl` every 10 simulated minutes (and at least 10 wall seconds apart) and rewrites
`key/answer_key.json`. On a restart it rolls the writer back to the checkpoint, replays commands handled since, and
catches up; the simulation is deterministic, so the data is the same as without the restart. A resume is refused
if the site file's sha256 or the code fingerprint (`code_fingerprint`: plantsim and each unit's package, comments and
docstrings ignored; `state/code.json`) differs from the run's start. `upgrade=True` (ADR 0011) instead keeps the
store and key up to the old key's end and builds new state there (`_new_state(at=(start_ms, k0))`: seeds from k0,
generators from k0, compressor rows offset by `_Lane.k0`); it reapplies users' commands, calls the optional
`Plant.resume_from(values)` with `state/last_values.json` (written at each checkpoint), cuts faults running at the
seam, and journals a `SITE` entry. Guide for consumers:
`docs/live-mode.md` at the repo root.
