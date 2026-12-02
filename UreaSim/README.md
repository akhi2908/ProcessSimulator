# UreaSim

Simulated plant-historian data from a generic urea plant (CO2 stripping), downstream of
[AmmoniaSim](https://github.com/akhi2908/AmmoniaSim), for building and testing root cause analysis and other process
agents. Built on the shared core [PlantSimCore](https://github.com/akhi2908/PlantSimCore). Not modelled on any real
plant or licensor's design.

**Status: v0.1 milestones complete.** The plant, its control, the coupling to AmmoniaSim, five faults, the process
description, the viewer and a 30-day coupled demo work. See `docs/PLAN.md` for what is assumed and what is
deferred.

## Setup
```
python3 -m venv .venv
.venv/bin/pip install -e ".[test]"
```
This installs `plantsim` from the tag pinned in `pyproject.toml`. When changing the core as well, check it out
next to this repo and run `.venv/bin/pip install -e ../PlantSimCore` afterwards.

## Run
```
.venv/bin/ureasim generate scenarios/baseline.yaml --out runs/baseline
.venv/bin/ureasim --help
```
Watch a run in the viewer (P&ID, DCS overview, trends and the physics):
```
.venv/bin/ureasim replay runs/baseline --db runs/baseline/live.sqlite
.venv/bin/streamlit run app/viewer.py -- --db runs/baseline/live.sqlite
```
`ureasim describe` writes `PROCESS_DESCRIPTION.md`; every run folder gets one too.

To run downstream of an AmmoniaSim run, add `upstream: <path to its run folder>` to the scenario (same start,
at most the same number of days). Its makeup H2 sets the CO2 and its NH3 product fills storage.

The 30-day demo (five faults, operator actions, data artifacts) runs downstream of AmmoniaSim's demo, checked out
next to this repo:
```
(cd ../AmmoniaSim && .venv/bin/ammsim generate scenarios/demo.yaml --out runs/demo)
.venv/bin/ureasim generate scenarios/demo.yaml --out runs/demo
```
The answer key (`runs/demo/key/`) is for scoring; keep it away from the agent under test.

Both demo runs in one site historian, tags prefixed `AMM:` and `UREA:` (PlantSimCore ADR 0006), and the site
viewer (one plant's P&ID, DCS and physics at a time; trends across both):
```
.venv/bin/plantsim site-replay sites/demo.yaml --db runs/site.sqlite
.venv/bin/streamlit run "$(.venv/bin/python -c 'import plantsim.app as a; print(a.__path__[0])')/site_viewer.py" -- --db runs/site.sqlite
```

## Tests
```
.venv/bin/pytest            # fast suite
.venv/bin/pytest -m slow    # dynamics, coupling and the 30-day demo (needs AmmoniaSim's demo run)
```
GitHub Actions (`.github/workflows/ci.yml`) runs the suite on every push to main and pull request.

## Docs
`docs/ARCHITECTURE.md`, `docs/PLAN.md` (milestones and status), `docs/references.md` (sources for every value),
`docs/decisions/` (ADRs), `CHANGELOG.md`.
