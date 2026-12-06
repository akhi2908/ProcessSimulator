# Architecture

UreaSim is a unit on the shared core `plantsim` (PlantSimCore), like AmmoniaSim. The core supplies tags, control,
instruments, disturbances, the scenario run loop and answer key, the historian, CLI, description builder and
viewer. This repo holds the urea-specific parts: physics, plant wiring, tag list, fault types and HMI layouts.
Milestones 1-7 deliver the plant, its control and dynamics, the coupling, the faults, the description and the
HMI (below).

## Layers
```mermaid
flowchart LR
    AMM[(AmmoniaSim run<br/>key/site_streams.parquet<br/>true NH3 product, makeup H2)] -->|scenario upstream:| RUN
    SC[scenario.yaml] --> RUN[core: scenario.run<br/>with ureasim.unit.UNIT]
    subgraph PLANT["Plant.step, every scan"]
        FEED[feeds: NH3 from storage,<br/>CO2 from makeup-H2 proxy] --> HP
        HP[HP loop: reactor, HP stripper,<br/>carbamate condenser, scrubber] --> LP[LP recirculation]
        LP --> EVAP[vacuum evaporation<br/>to urea melt]
        LP -->|carbamate| HP
        INST[core: instruments<br/>incl. lab samples] --> CTL[core: control]
        CTL --> FEED & HP & LP & EVAP
    end
    RUN --> PLANT
    RUN --> KEY[(key/answer_key.json<br/>incl. upstream record)]
    PLANT --> MEAS[measured array] --> HIST[core: historian] --> PQ[(historian.parquet)]
    PQ --> REP[core: replay] --> DB[(live.sqlite)] --> VW[core: app.viewer<br/>with urea P&ID and DCS layouts]
```

## Modules so far
- `ureasim/params.py`: every number, tagged with its source, `[CAL]` or `[ASM]` (ADR 0009).
- `ureasim/thermo.py`: dehydration equilibrium `k_eq(t)`, equilibrium conversion `x_eq(t, nc, hc)`,
  `driving_force(n, t)`.
- `ureasim/reactor.py`: steady-state reactor `run(feed, t_in) -> (outlet kmol/s, stage temperatures)`, `design_feed()`.
- `ureasim/loop.py`: HP loop `solve(load) -> dict of streams and duties`; stripper, scrubber, condenser; the LP
  section is a boundary stream (`lp_return`); the design steady state the dynamic plant starts from.
- `ureasim/process.py`: dynamic process, `Process.step(Inputs, dt)`; HP gas space solved algebraically (ADR 0010).
- Feeds (ADR 0007, 0011): `Plant(seed, start_hour_local, streams=df)` reads the upstream run's makeup H2 (CO2 =
  0.25 x H2, into the compressor suction header under PIC-100) and NH3 product (into storage, LI-100; surplus
  leaves by ship, FI-105, ADR 0014) each minute; in a live upgrade `resume_from(values)` takes the NH3 inventory
  from the old run's LI-100 (PlantSimCore ADR 0011);
  without `streams` the feeds are constant at design.
- `ureasim/plant.py`: `Plant` = process + 11 PI loops (`CONTROLLERS`; NH3 flow FIC-102 ratioed to FI-101 with
  AIC-201 as the ratio trim, ADR 0012, 0013) + instruments + disturbances; `step()`,
  `set(tag, value)`, `apply_faults()`.
- `ureasim/tags.py` (tag registry), `scenario.py` (the five fault types, ADR 0013; `Plant.apply_faults` maps them), `describe.py`,
  `unit.py` (`UNIT`), `cli.py` (`ureasim generate | replay | describe`).
- `templates/process_physics.md`: the fixed physics text; `describe.py` adds the generated design basis, loop and
  tag tables (core `plantsim.describe`).
- `app/dcs.py`, `app/pid.py`: urea DCS overview and P&ID layouts on the core's renderers; `app/viewer.py` runs the
  core viewer with them (`UREASIM_DB`).

## Interfaces (from PlantSimCore v0.2.0)
- `UNIT` (`plantsim.unit.Unit`): name `ureasim`, tags, faults, dt, `make_plant`, `describe`.
- `make_plant(seed, start_hour_local, streams=df)`: `df` is the upstream AmmoniaSim run's streams, one row per
  minute (`makeup_t_h`, `makeup_h2_kmol_h`, `makeup_n2_kmol_h`, `nh3_product_t_h`), true values.
- Run folder and answer-key isolation as in AmmoniaSim; the answer key also records the upstream run.
