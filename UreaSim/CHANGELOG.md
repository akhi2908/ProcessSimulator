# Changelog

## 0.2.0 (2026-12-06, tag ureasim-v0.2.0)
- `Plant.resume_from(values)`: a live upgrade (PlantSimCore ADR 0011) carries the NH3 inventory (LI-100) over.
- PROCESS_DESCRIPTION.md: transmitters are recalibrated every 60 days (PlantSimCore ADR 0010).
- NH3 export by ship (ADR 0014): at 80 % storage a ship loads 15,000 t at 600 t/h, so storage no longer fills in
  long runs (a live site reached 100 % after ~55 days). New tag FI-105 (NH3 export to ships), on the DCS and P&ID:
  67 tags. 30-day demos never reach 80 %: no ship, so FI-105's true flow is 0 and its reading is instrument noise
  and offset near the bottom of range, like FI-103's. They do get a different noise realization (the instruments
  draw noise for one more tag) and different spike tags (picked by tag position); faults are unchanged.
- Live mode (PlantSimCore ADR 0008): fault `live` ranges and `ACTIONS` in `scenario.py`; `sites/live.yaml`, the
  live ammonia-urea site (UreaSim's venv now also installs AmmoniaSim). Slow tests: `test_live_ranges.py` and
  `test_live_site.py` (two weeks live: first week quiet, no tag pinned at a limit, CO2 follows the makeup gas).
- `Plant.feed(row)`: the upstream plant's streams for the current minute (live mode, PlantSimCore ADR 0008);
  equal to the batch streams path. Depends on `plantsim>=0.4,<0.5`.
- Depends on `plantsim>=0.3,<0.4` from `../PlantSimCore` in the same repo (PlantSimCore ADR 0007); CI runs
  from the repo root; release tags are `ureasim-vX.Y.Z`.
- `sites/demo.yaml` (needs `plantsim` 0.3) puts AmmoniaSim's and UreaSim's demo runs in one site historian
  (`plantsim site-replay`) with a site viewer.

## 0.1.0 (2026-12-02, tag ureasim-v0.1.0)
- Milestone 9: CI runs UreaSim's fast and slow suites against every core commit, downstream of a
  freshly generated AmmoniaSim demo run.
- Milestone 8: 30-day coupled demo (`scenarios/demo.yaml`) downstream of AmmoniaSim's demo: the five faults, four
  operator-action distractors, node outages, stuck tags and spikes. Generates in about 30 s; no measured tag pinned
  at a range limit. `test_runtime.py` (slow).
- Milestone 7: process physics text (`templates/process_physics.md`) and a fuller design basis in the generated
  `PROCESS_DESCRIPTION.md`; urea DCS overview (`app/dcs.py`), P&ID (`app/pid.py`) and the Streamlit viewer
  (`app/viewer.py`). `test_describe.py`, `test_dcs.py`, `test_pid.py`, `test_viewer.py`.
- Milestone 6: the five faults (stripper efficiency loss, condenser fouling, NH3 flowmeter bias, CO2 compressor
  capacity loss, biuret excursion) with root causes and evidence tags in the answer key. New NH3 flow loop FIC-102
  (cascade from AIC-201), compressor capacity limit, evaporator biuret with a lab tag AI-702. ADR 0013.
  `test_faults.py`.
- Milestone 4: load-change dynamics. NH3 ratioed to the CO2 flow with AIC-201 as the ratio trim; the HP gas-space
  residence scales with throughput. A ramp to 70 % load and back keeps N/C within 0.1 and the reactor outlet within
  2 K; three days at design do not drift. ADR 0012. `test_dynamics.py` (slow).
- Milestone 5: coupling to AmmoniaSim. CO2 (0.25 x makeup H2) into a suction header held by PIC-100 (replaces
  FIC-101); NH3 product into storage (LI-100). The AmmoniaSim demo's makeup cut cuts urea from 2,201 to 2,050 t/d
  and recovers. ADR 0011. `test_coupling.py`.
- Milestone 3: dynamic plant (`process.py`, `plant.py`, `tags.py`) with 10 PI loops, LP section and vacuum
  evaporator to a 99.7 % melt; `UNIT` and the `ureasim` CLI (generate, replay, describe). ADR 0010.
  `test_closed_loop.py`, `test_cli.py`.
- Milestone 2: HP loop steady state (`loop.py`): stripper, scrubber and carbamate condenser around the reactor;
  converges at 70-110 % load; atom balances close. One more assumed value (stripper efficiency). `test_loop.py`,
  `test_balances.py`.
- Milestone 1: reactor thermo and steady-state model (`params.py`, `thermo.py`, `reactor.py`) calibrated to the
  open-source CO2-stripping design point; three values assumed (ADR 0009). `test_thermo.py`, `test_reactor.py`.
- Scaffold: package on `plantsim` 0.2, docs (plan, architecture, references), ADRs 0001-0008, CI.
