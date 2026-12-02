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
        APP[app.viewer, app.site_viewer,<br/>app.dcs, app.pid]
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
Semver. Units declare `plantsim>=0.3,<0.4` and use the core from the same checkout (ADR 0007). An interface
change bumps the minor version and updates every unit in the same commit; `scripts/test_units.sh` must pass before a core commit.

## Site historian (ADR 0006)
`plantsim.site.replay(site.yaml, db)` reads each unit's `historian.parquet`, `tags.csv` and
`PROCESS_DESCRIPTION.md` (never `key/`), prefixes tag, loop and DCS node names with the unit prefix and streams
everything into one store through `historian.replay_site`. Single-unit `replay(run, db)` is
`replay_site([("", run)], db)`, unchanged. `Historian.site()` returns the site record (name; per unit prefix, title,
app folder, description) or None. `app/site_viewer.py` loads each unit's `app/dcs.py` and `app/pid.py` by path and
gives them the unit's values with the prefix removed.
