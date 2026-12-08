# AGENTS.md: guide for coding agents

ProcessSimulator generates realistic **plant historian data** from dynamic models of generic process units, with
hidden faults, operator actions and data artifacts, plus a separate **answer key**. Its purpose is building and
evaluating root cause analysis (RCA) and other process agents. Not modelled on any real plant or licensor.

Two ways to get data: **batch** (a scenario run to a run folder, then replayed into a store) and **live**
(the site runs all the time, with months of history from the first start and random events; `docs/live-mode.md`,
the guide for applications that use the simulator).

Read this file first (open decisions and next steps are in `ROADMAP.md`), then the package you are changing: its `README.md`, `docs/ARCHITECTURE.md`, `docs/PLAN.md`
(status and deferred work) and `docs/decisions/` (ADRs). Working rules are in `.claude/CLAUDE.md`.

## Repository map

| Folder | Package / CLI | Contents |
|---|---|---|
| `PlantSimCore/` | `plantsim` / `plantsim` | Shared core. `unit.Unit` (the interface every unit implements), `tags`, `control` (PI, valve), `instruments` (noise, lag, drift, analyzer and lab sampling), `disturbances` (OU), `scenario` (YAML, fault shapes, run loop, answer key), `historian` (artifacts, swinging-door compression batch and streaming, 1-min grid, SQLite replay, `Historian` client), `streams` (unit coupling), `site` (site historian, `plantsim` CLI), `live` (live mode: engine, SQLite writer, command inbox), `faultgen` (random faults, actions, artifacts), `describe`, `cli` (`make_cli`), `app/` (Streamlit viewer, site viewer, DCS and P&ID renderers). Toy unit for tests: `tests/toyunit.py`. |
| `AmmoniaSim/` | `ammsim` / `ammsim` | Ammonia synthesis loop: makeup gas, recycle compressor, three-bed quench converter, heat recovery, water cooler, separator, purge. 62 tags, 7 PI loops plus a speed controller, 5 faults. Exports streams for UreaSim. Exploration notebook `notebooks/explore.ipynb`. |
| `UreaSim/` | `ureasim` / `ureasim` | CO2-stripping urea plant: CO2 compressor, NH3 storage with export by ship, HP stripper, HP carbamate condenser with steam drum, reactor (3 stages), LP recirculation, vacuum evaporator to melt. 67 tags, 11 PI loops, 5 faults. Runs downstream of an AmmoniaSim run. `sites/demo.yaml` is the two-plant site; `sites/live.yaml` the live site. |

Each unit package has the same layout: `params.py` (every number, tagged with its source or `[ASM]` assumed /
`[CAL]` calibrated; sources in `docs/references.md`), physics modules, `plant.py` (process + controllers + valves +
instruments + disturbances, `CONTROLLERS`, `Plant`), `tags.py` (tag registry), `scenario.py` (`FAULTS` table),
`describe.py` + `templates/process_physics.md` (the generated `PROCESS_DESCRIPTION.md`), `unit.py` (`UNIT`),
`cli.py`, `app/dcs.py` and `app/pid.py` (HMI layouts), `app/viewer.py`, `scenarios/*.yaml`, `tests/`.

## Setup and commands

One venv per package; install a unit together with the local core in one command (an unrelated `plantsim` exists
on PyPI; the units' range `plantsim>=0.4,<0.5` excludes it):
```
python3 -m venv AmmoniaSim/.venv && AmmoniaSim/.venv/bin/pip install -e ./PlantSimCore -e "./AmmoniaSim[test]"
python3 -m venv UreaSim/.venv && UreaSim/.venv/bin/pip install -e ./PlantSimCore -e ./AmmoniaSim -e "./UreaSim[test]"   # AmmoniaSim too: the live site runs both
python3 -m venv PlantSimCore/.venv && PlantSimCore/.venv/bin/pip install -e "./PlantSimCore[test]"
```
Unit CLI (`ammsim` or `ureasim`, run from the unit folder with its venv):
```
<unit> generate scenarios/demo.yaml --out runs/demo        # simulate; writes a run folder
<unit> replay runs/demo --db runs/demo/live.sqlite [--speed 600]   # stream into a live store; --speed 0 = all at once
<unit> describe --out PROCESS_DESCRIPTION.md
streamlit run app/viewer.py -- --db runs/demo/live.sqlite  # P&ID, DCS, trends, physics
```
Site (several units in one store): `plantsim site-replay sites/demo.yaml --db runs/site.sqlite`, then
`streamlit run <plantsim>/app/site_viewer.py -- --db runs/site.sqlite`.

Web app (site stores; PlantSimCore ADR 0012): `plantsim serve runs/site.sqlite [--port 8000]`, then open
http://127.0.0.1:8000. It serves `web/dist`: build it once with `cd web && npm ci && npm run build`. For front-end
work, `npm run dev` in `web/` (proxies `/api` to port 8000). API: `GET /api/site`, `/api/tags`, `/api/latest`,
`/api/query?tag=&start=&end=` (epoch ms), `/api/events`, `/api/journal`, `/api/commands`,
`/api/units/{prefix}/pid|dcs|physics`; `POST /api/commands` {tag, value, user, note} on a live site.

Live site (from `UreaSim/`, a venv with AmmoniaSim installed too: `pip install -e ../AmmoniaSim`):
```
plantsim live sites/live.yaml --out runs/live [--fresh | --upgrade] [--backfill-days 182.5] [--start T] [--until T|now]
plantsim set runs/live UREA:TIC-701.SP 141 --user alice [--note ...]     # setpoint, mode or output change
plantsim commands runs/live                                              # their status
```
Output: `site.sqlite` (the store), `commands.sqlite` (inbox), `key/answer_key.json` (hidden, grows),
`state/checkpoint.pkl` (hidden). A restart resumes from the checkpoint; it is refused if the site file or the
simulator code changed since the run started. Then `--upgrade` continues with the new code and keeps the history
(a seam marked in the journal; ADR 0011), or `--fresh` starts again with a new backfill. The site viewer on `site.sqlite` also sends setpoint changes and
shows the journal. Details, store layout and the writer interface: `docs/live-mode.md`.

Timings: AmmoniaSim 30 days ~4-5 min; UreaSim 30 days ~40 s; replay of both into a site store ~12 s.

## What a run folder contains (the data contract)

`<unit> generate` writes:

| File | Content |
|---|---|
| `historian.parquet` | Primary record, long format: `tag`, `timestamp` (UTC), `value` (float32), `quality` (0 good, 1 uncertain, 2 bad). Swinging-door compressed per tag, so timestamps are irregular. A node outage is one BAD point, then nothing until a good point. |
| `historian_60s.parquet` | Same data on a 1-minute grid, one column per tag; linear interpolation (status tags held); NaN during outages. |
| `tags.csv` | Tag dictionary: `tag, description, units, range_lo, range_hi, instrument_class, role, loop, dcs_node, transport_lag_s, compression_deadband_pct, sensor_lag_s, update_period_s`. `role` is PV, SP, OP, MODE (controller) or IND (indicator). |
| `PROCESS_DESCRIPTION.md` | Generated from the code: flowsheet, design basis, fixed physics text, control loops, every tag, instrument classes. Agent-facing. |
| `key/answer_key.json` | **Hidden from agents.** `scenario, seed, start, end`; `faults[]` (`type, start_utc, end_utc, magnitude, magnitude_units, onset_ramp_hours, root_cause, evidence_tags`); `operator_actions[]` (`time_utc, tag, value, note`); `artifacts` (`outages, stuck, spikes_per_day, spikes`); `upstream` (downstream runs: upstream `scenario, seed, streams_sha256`). |
| `key/site_streams.parquet` | AmmoniaSim only: true makeup gas and NH3 product per minute (`makeup_t_h, makeup_h2_kmol_h, makeup_n2_kmol_h, nh3_product_t_h`), the input to UreaSim. Hidden (true values). |

Tags follow ISA naming (`FI` flow, `TI` temperature, `PI` pressure, `LI` level, `AI` analyzer; `xIC` controller
with `.PV/.SP/.OP/.MODE`; `xV-nnn.POS` valve position). MODE: 0 MAN, 1 AUTO. Instrument classes add lag, coloured
noise, resolution, drift (reset by a recalibration every 60 days, first after day 30); analyzers sample every 5 min with a delay; `lab` tags sample every 6 h, reported later.
Artifacts that are not process events: DCS node outages (bad quality), stuck readings (good quality, frozen) and
single-sample spikes.

## Scenarios (YAML)

```yaml
name: demo
start: 2025-06-01T00:00:00Z
days: 30
seed: 43
utc_offset_hours: 3
upstream: ../../AmmoniaSim/runs/demo          # optional, downstream units only; relative to this file
faults:   [{type: condenser_fouling, start_day: 17.0, end_day: 22.0, ramp_hours: 72, magnitude: 0.3}]
actions:  [{day: 16.0, tag: TIC-701.SP, value: 141.0, note: evaporator temperature setpoint raised}]
outages:  [{node: NODE-B, day: 13.2, minutes: 30}]
stuck:    [{tag: TI-202, day: 9.5, minutes: 300}]
spikes_per_day: 1.0
```
Fault severity ramps linearly over `ramp_hours`, holds, and ramps down over 30 min after `end_day`. `magnitude`
defaults to the fault table's `default`. Unknown fault types are rejected. Actions accept `<loop>.SP`,
`<loop>.MODE`, `<loop>.OP` (in MAN) and, for AmmoniaSim, `SIC-201.SP`.

## Units and their faults

Fault tables (type, default magnitude, units, root cause, evidence tags) are in each unit's `scenario.py`; how a
fault acts on the process is in `Plant.apply_faults` (`plant.py`).

- **AmmoniaSim**: `oxygenate_slip`, `cooler_fouling`, `valve_stiction`, `makeup_hn_upset`,
  `level_transmitter_bias`. Loops: FIC-101, TIC-301, TIC-302, TIC-303, LIC-501, FIC-503, AIC-502, SIC-201 (speed).
- **UreaSim**: `stripper_efficiency_loss`, `condenser_fouling`, `nh3_flowmeter_bias`, `co2_compressor_capacity`,
  `biuret_excursion`. Loops: PIC-100, AIC-201 (N/C, cascades to FIC-102), FIC-102, PIC-201, FIC-301, LIC-301,
  LIC-501, FIC-502, LIC-601, TIC-701, PIC-701.
- Each demo scenario (`scenarios/demo.yaml`) has the unit's five faults, operator-action distractors and
  artifacts over 30 days; the first days are normal.

## Coupling and the site historian

- **Coupling** (PlantSimCore ADR 0004; UreaSim ADR 0007, 0011): one way, offline. AmmoniaSim writes true streams
  to `key/site_streams.parquet`; a UreaSim scenario with `upstream:` reads them each minute: CO2 available =
  0.25 x makeup H2 (into the CO2 compressor suction header), NH3 product into storage. AmmoniaSim's demo makeup cut
  (days 14.5-15.2) appears in the urea plant as a CO2 cut. Generate the upstream run first.
- **Site historian** (PlantSimCore ADR 0006): `site.yaml` lists units (`prefix, title, run, app`); `site-replay`
  merges their runs into one store with tags prefixed (`AMM:PI-501`, `UREA:FI-101`; loops and DCS nodes too).

## Reading the live store (what an RCA agent uses)

```python
from plantsim.historian import Historian
h = Historian("runs/demo/live.sqlite")      # read-only; every read is capped at h.now()
h.now(); h.start()                           # simulated clock (advances during replay)
h.tags()                                     # tag dictionary (DataFrame)
h.query("PI-501", start=None, end=None, resample="5min")   # points, or mean of good values per interval
h.latest()                                   # latest value of every tag
h.events()                                   # setpoint and mode changes (operator entries)
h.site()                                     # site store: {name, units:[{prefix, title, app, description}]}; else None
h.phase()                                    # live store: 'backfill' | 'catchup' | 'live'; else None
h.journal()                                  # live store: operator entries with user and note
```
In a live store `latest()` is the snapshot table and `query()` ends with it, so trends reach `now()`.

## Answer-key isolation (do not break)

An agent under evaluation gets a run folder **without `key/`**, or only the live store (live mode: never
`key/` or `state/`; the inbox `commands.sqlite` is safe to share). The store and the
`Historian` client never contain key content (tested). This repository's source also reveals the faults
(`scenario.py`, `scenarios/*.yaml`): never give it to an agent being evaluated. The viewers show no fault overlay.
`PROCESS_DESCRIPTION.md` describes physics only, not faults.

## Changing things

- **Physics or parameters**: values go in `params.py` with a source tag; record new sources or assumptions in
  `docs/references.md`; decisions in an ADR. AmmoniaSim has a golden snapshot (`pytest --update-golden
  tests/test_determinism.py` after an intentional change).
- **A fault**: add it to the unit's `FAULTS` (with `evidence` tags and `live` ranges for the generator), map it in
  `Plant.apply_faults` (an `Inputs` factor or an instrument bias via `self.inst.bias`), and add its signature to
  `tests/test_faults.py`; `tests/test_live_ranges.py` checks its largest live magnitude.
- **A distractor action**: add it to the unit's `ACTIONS` (`scenario.py`).
- **A tag**: add it to `tags.py`, its true value in `Plant._true_values`, and place it exactly once in
  `app/dcs.py` and `app/pid.py` (tests enforce this).
- **A unit**: implement `plantsim.unit.Unit` (see `PlantSimCore/tests/toyunit.py`, the smallest example, and
  `PlantSimCore/docs/ARCHITECTURE.md`); give it `app/dcs.py`, `app/pid.py`, `app/viewer.py`; add it to the root
  CI workflow's `units` job. For live sites: an upstream plant has `streams()`, a downstream one `feed(row)`.
- **The live store or writer interface**: a breaking change for consumers (`docs/live-mode.md`, PlantSimCore ADR
  0009): avoid it; otherwise flag it in the changelog and that guide.
- **The core**: run `sh PlantSimCore/scripts/test_units.sh` (and `-m slow`) before committing; an interface
  change bumps the minor version and updates every unit in the same commit (PlantSimCore ADR 0007).
- Keep docs in step: the package's ARCHITECTURE (Mermaid diagram), PLAN (tick with the commit hash), CHANGELOG, and
  this file when commands, capabilities or data contracts change.

## Tests and CI

```
cd PlantSimCore && .venv/bin/pytest                 # core, ~5 s
sh PlantSimCore/scripts/test_units.sh               # every unit's fast suite
sh PlantSimCore/scripts/test_units.sh -m slow       # slow suites (dynamics, coupling, 30-day runtime guards)
```
UreaSim's coupled slow tests need `AmmoniaSim/runs/demo` (generate it first) and are skipped without it.
`.github/workflows/ci.yml` runs all of the above on every push and pull request, generating AmmoniaSim's demo first.

## Known limits

Assumed values (`[ASM]` in `params.py`) and deferred work are listed in each unit's `docs/PLAN.md` ("Later") and
`docs/references.md`. The datasets have not had an expert realism review.
