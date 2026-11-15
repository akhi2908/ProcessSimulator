# Architecture

## Layers
```mermaid
flowchart LR
    SC[scenario.yaml] --> RUN[scenario.run]
    subgraph PLANT["Plant.step, every 10 s scan"]
        INST[instruments.InstrumentBank<br/>true values to measured tags] --> CTL[control.PI and Valve<br/>act on measured PVs]
        CTL --> LOOP[loop.Loop.step<br/>process model]
        LOOP --> CONV[converter.step<br/>numba, 3-bed quench converter]
        LOOP --> INST
    end
    RUN --> PLANT
    PLANT --> MEAS[measured array<br/>scans x tags]
    RUN --> KEY[(key/answer_key.json)]
    MEAS --> ART[historian.apply_artifacts<br/>stuck, spikes, outages]
    ART --> CMP[historian.compress<br/>swinging door]
    CMP --> PQ[(historian.parquet<br/>historian_60s.parquet)]
    PQ --> REP[historian.replay]
    REP --> DB[(live.sqlite, WAL)]
    DB --> HC[Historian client<br/>read-only, capped at now]
    HC --> AG[agents]
    HC --> VW[app/viewer.py]
    DESC[describe.build] --> PD[PROCESS_DESCRIPTION.md]
    TPL[templates/process_physics.md] --> DESC
```

| Module | Responsibility |
|---|---|
| `params.py` | Every constant, with its source ([MS98], [AS08], [CAL]). |
| `thermo.py` | Temkin-Pyzhev rate, equilibrium, NH3 vapour pressure. |
| `converter.py` | Compiled converter kernel; `simulate_open_loop` for the [MS98] converter-only setup. |
| `loop.py` | Loop model: `Loop.step(Inputs, dt) -> dict` of process values. Pure physics, no noise or control. |
| `control.py` | PI (velocity form, MAN/AUTO, clamped) and valve positioner with optional stiction. |
| `tags.py` | Tag registry (name, units, range, instrument class, role, DCS node, delay). |
| `instruments.py` | Measurement layer, vectorised over tags. Controllers see measured values. |
| `plant.py` | Wires loop + controllers + valves + instruments + disturbances. `Plant.step() -> measured vector`, `Plant.set(tag, value)` for operator entries, `Plant.mod` for fault modifiers. |
| `scenario.py` | YAML scenario, fault types (`FAULTS`), run loop, answer key. |
| `historian.py` | Artifacts, compression, grid, tags table, SQLite replay writer, read-only `Historian` client. |
| `describe.py` | PROCESS_DESCRIPTION.md = fixed `templates/process_physics.md` + generated tables. |
| `cli.py` | `ammsim generate | replay | describe`. |
| `app/viewer.py` | Streamlit live viewer; reads only through `Historian`. |

## Interfaces
- `Loop.step(u: Inputs, dt) -> dict`. Keys are documented in `loop.py`. Stateful: catalyst temperatures, loop gas
  holdup (5 components), converter feed temperature, separator liquid volume, bed-1 poisoning coverage.
- `Plant.step() -> np.ndarray` in `tags.NAMES` order. The order of operations each scan: measure, controllers,
  valves, process step.
- `Historian(db)`: `now()`, `start()`, `tags()`, `query(tag, start, end, resample)`, `latest()`, `events(start, end)`.
  Every read is capped at `now()`.

## Run folder
```
runs/<name>/historian.parquet       long format: tag, timestamp (UTC), value, quality
runs/<name>/historian_60s.parquet   1-minute grid
runs/<name>/tags.csv
runs/<name>/PROCESS_DESCRIPTION.md
runs/<name>/key/answer_key.json     faults, operator actions, artifacts; never read by the Historian client
runs/<name>/live.sqlite             created by `ammsim replay`
```

## Where the answer key lives and why
Only in `key/`. Agents under evaluation get the run folder without `key/`, or only the SQLite store (ADR 0005).

## Simplifications (deliberate)
Gas holdup in the converter is neglected; the loop gas is one lumped, well-mixed volume; heat exchangers other than
the converter feed interchanger have no dynamics; the makeup gas compressor is not modelled except for its power;
thermodynamics are ideal-gas with calibrated corrections (see docs/references.md).
