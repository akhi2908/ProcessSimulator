# ProcessSimulator

Simulated plant-historian data from generic process units, for building and testing root cause analysis and other
process agents. Each unit is a dynamic process model with its control loops, instruments, faults and data
artifacts; it writes a historian dataset and a separate answer key. Not modelled on any real plant or licensor.

**Coding agents: start with [`AGENTS.md`](AGENTS.md)** (what the simulator provides, data contracts, commands,
answer-key isolation). Open decisions and next steps: [`ROADMAP.md`](ROADMAP.md).

| Folder | Package | What it is |
|---|---|---|
| [`PlantSimCore/`](PlantSimCore) | `plantsim` | Shared core: tags, PI control, instruments, scenarios and answer keys, historian (compression, live SQLite store, site historian), CLI, description builder, Streamlit viewers. |
| [`AmmoniaSim/`](AmmoniaSim) | `ammsim` | Ammonia synthesis loop (three-bed quench converter, separator, recycle). |
| [`UreaSim/`](UreaSim) | `ureasim` | CO2-stripping urea plant, downstream of AmmoniaSim: its CO2 and NH3 come from an AmmoniaSim run. |

## Setup
One venv per unit, with the core from this checkout (install both in one command so pip uses the local core):
```
python3 -m venv AmmoniaSim/.venv && AmmoniaSim/.venv/bin/pip install -e ./PlantSimCore -e "./AmmoniaSim[test]"
python3 -m venv UreaSim/.venv && UreaSim/.venv/bin/pip install -e ./PlantSimCore -e ./AmmoniaSim -e "./UreaSim[test]"
python3 -m venv PlantSimCore/.venv && PlantSimCore/.venv/bin/pip install -e "./PlantSimCore[test]"
```

## The coupled demo
```
cd AmmoniaSim && .venv/bin/ammsim generate scenarios/demo.yaml --out runs/demo && cd ..   # 30 days, ~4-5 min
cd UreaSim && .venv/bin/ureasim generate scenarios/demo.yaml --out runs/demo                # ~40 s
.venv/bin/plantsim site-replay sites/demo.yaml --db runs/site.sqlite                       # both plants, one store
.venv/bin/streamlit run "$(.venv/bin/python -c 'import plantsim.app as a; print(a.__path__[0])')/site_viewer.py" -- --db runs/site.sqlite
```
Each run's `key/` folder holds the answer key; keep it away from the agent under test. More in each folder's
README and `docs/`.

## The live site
The ammonia-urea site running all the time, with 6 months of history built on the first start, random faults,
operator actions and artifacts, and setpoint changes accepted while it runs. Guide for applications that use it:
[`docs/live-mode.md`](docs/live-mode.md).
```
cd UreaSim && .venv/bin/plantsim live sites/live.yaml --out runs/live     # backfill, then real time; Ctrl-C stops, rerun resumes
.venv/bin/plantsim live sites/live.yaml --out runs/live --upgrade        # after updating the simulator: history kept
.venv/bin/plantsim set runs/live UREA:TIC-701.SP 141 --user alice
```

## Tests
```
PlantSimCore/.venv/bin/pytest PlantSimCore     # core
sh PlantSimCore/scripts/test_units.sh          # every unit's fast suite; add -m slow for the slow ones
```
GitHub Actions (`.github/workflows/ci.yml`) runs all of it, including the coupled slow tests, on every push.

Release tags are per package: `plantsim-vX.Y.Z`, `ammsim-vX.Y.Z`, `ureasim-vX.Y.Z`.
