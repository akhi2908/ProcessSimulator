# Architecture

The unit-agnostic machinery (tags, control, instruments, scenario run loop, historian, CLI, description
builder, viewer and HMI drawing primitives) is the shared core `plantsim` in `../PlantSimCore` (ADR 0007).
This repo holds the ammonia-specific parts: physics, plant wiring, tag list, fault types, layouts. Boxes marked
*core* below are plantsim modules.

## Layers
```mermaid
flowchart LR
    SC[scenario.yaml] --> RUN[core: scenario.run<br/>with ammsim.unit.UNIT]
    subgraph PLANT["Plant.step, every 10 s scan"]
        INST[core: instruments.InstrumentBank<br/>true values to measured tags] --> CTL[core: control.PI and Valve<br/>act on measured PVs]
        CTL --> LOOP[loop.Loop.step<br/>process model]
        LOOP --> CONV[converter.step<br/>numba, 3-bed quench converter]
        LOOP --> INST
    end
    RUN --> PLANT
    PLANT --> MEAS[measured array<br/>scans x tags]
    RUN --> KEY[(key/answer_key.json)]
    RUN -->|Plant.streams, 1/min| STR[(key/site_streams.parquet<br/>true makeup and NH3 product)]
    STR --> URE[UreaSim feeds<br/>one-way coupling]
    MEAS --> ART[core: historian.apply_artifacts<br/>stuck, spikes, outages]
    ART --> CMP[core: historian.compress<br/>swinging door]
    CMP --> PQ[(historian.parquet<br/>historian_60s.parquet)]
    PQ --> REP[core: historian.replay]
    PQ --> NB[notebooks/explore.ipynb<br/>artifacts, residuals, candidates]
    REP --> DB[(live.sqlite, WAL)]
    DB --> HC[core: Historian client<br/>read-only, capped at now]
    HC --> AG[agents]
    HC --> VW[core: app.viewer<br/>called by app/viewer.py<br/>views: P&ID, DCS, Trends, Physics]
    PIDV[app/pid.py<br/>P&ID layout and drawing<br/>core: pid primitives] --> VW
    DCSV[app/dcs.py<br/>DCS layout, all tags<br/>core: dcs rendering] --> VW
    DESC[describe.build<br/>core: describe.build] --> PD[PROCESS_DESCRIPTION.md]
    TPL[templates/process_physics.md] --> DESC
    DESC -->|Physics tab| VW
```

| Module | Responsibility |
|---|---|
| `params.py` | Every constant, with its source ([MS98], [AS08], [CAL]). |
| `thermo.py` | Temkin-Pyzhev rate, equilibrium, NH3 vapour pressure. |
| `converter.py` | Compiled converter kernel; `simulate_open_loop` for the [MS98] converter-only setup. |
| `loop.py` | Loop model: `Loop.step(Inputs, dt) -> dict` of process values. Pure physics, no noise or control. |
| `tags.py` | The unit's tag list (`plantsim.tags.Tag`: name, units, range, instrument class, role, DCS node, delay). |
| `plant.py` | Wires loop + controllers + valves + instruments + disturbances. `Plant.step() -> measured vector`, `Plant.set(tag, value)` for operator entries, `Plant.apply_faults([(type, magnitude)])` maps scenario faults onto `Plant.mod` modifiers. |
| `scenario.py` | Fault types (`FAULTS`). Loading, fault shapes, the run loop and the answer key are `plantsim.scenario`. |
| `unit.py` | `UNIT`: this simulator as a `plantsim.unit.Unit` (tags, faults, scan, plant factory, description). |
| `describe.py` | Flowsheet text and design-basis rows; `plantsim.describe.build` adds the fixed `templates/process_physics.md` and the generated tables. |
| `cli.py` | `ammsim generate | replay | describe` = `plantsim.cli.make_cli(UNIT)`. |
| `app/viewer.py` | Calls `plantsim.app.viewer.main` with this unit's renderers: Streamlit live viewer with four views chosen by a selector (only the chosen one runs on each refresh): P&ID, DCS overview, trends, physics (the generated process description). Reads only through `Historian`. |
| `app/pid.py` | P&ID-style SVG (primitives from `plantsim.app.pid`): equipment symbols, process lines, ISA instrument bubbles at their measurement points with live values; `placed_tags()` lists what is shown. Embedded as an image because `st.html` strips inline SVG. |
| `notebooks/explore.ipynb` | Offline exploration of one run folder: data-quality map (outages, stuck, spikes, with saturation/MAN/sticking hints), operator actions, physics and redundancy residuals, robust z-scores against a baseline, candidate windows, drill-down plots. Reads only the parquet files and `tags.csv`, never `key/` (`test_notebook.py`). |
| `app/dcs.py` | DCS overview layout (HTML rendering in `plantsim.app.dcs`): every tag grouped by process area in flow order; `layout_tags()` lists what is shown. |

## Interfaces
- `Loop.step(u: Inputs, dt) -> dict`. Keys are documented in `loop.py`. Stateful: catalyst temperatures, loop gas
  holdup (5 components), converter feed temperature, separator liquid volume, bed-1 poisoning coverage.
- `UNIT` (`plantsim.unit.Unit`) is what the core runs: `plantsim.scenario.run(UNIT, scenario)`.
- `Plant.step() -> np.ndarray` in `tags.NAMES` order. The order of operations each scan: measure, controllers,
  valves, process step.
- `Plant.streams() -> dict`: `makeup_t_h`, `makeup_h2_kmol_h`, `makeup_n2_kmol_h`, `nh3_product_t_h` (true values),
  collected once per simulated minute by `plantsim.scenario.run` (PlantSimCore ADR 0004).
- `plantsim.historian.Historian(db)`: `now()`, `start()`, `tags()`, `query(tag, start, end, resample)`, `latest()`, `events(start, end)`.
  Every read is capped at `now()`.

## Run folder
```
runs/<name>/historian.parquet       long format: tag, timestamp (UTC), value, quality
runs/<name>/historian_60s.parquet   1-minute grid
runs/<name>/tags.csv
runs/<name>/PROCESS_DESCRIPTION.md
runs/<name>/key/answer_key.json     faults, operator actions, artifacts; never read by the Historian client
runs/<name>/key/site_streams.parquet  true makeup gas and NH3 product per minute, for UreaSim (true values, so
                                      they stay in key/: they would reveal instrument faults)
runs/<name>/live.sqlite             created by `ammsim replay`
```

## Where the answer key lives and why
Only in `key/`. Agents under evaluation get the run folder without `key/`, or only the SQLite store (ADR 0005).

## Simplifications (deliberate)
Gas holdup in the converter is neglected; the loop gas is one lumped, well-mixed volume; heat exchangers other than
the converter feed interchanger have no dynamics; the makeup gas compressor is not modelled except for its power;
thermodynamics are ideal-gas with calibrated corrections (see docs/references.md).
