# AmmoniaSim

Simulated plant-historian data from a generic ammonia synthesis loop, for building and testing root cause
analysis and other process agents. Inspired by the HistorianRCA benchmark. Not modelled on any real plant.

## Setup
```
python3 -m venv .venv
.venv/bin/pip install -e ".[test]"
```
This installs the shared core `plantsim` (control, instruments, historian, CLI, viewer) from
[PlantSimCore](https://github.com/akhi2908/PlantSimCore) at the tag pinned in `pyproject.toml`. When changing the
core as well, check it out next to this repo and run `.venv/bin/pip install -e ../PlantSimCore` afterwards; that
editable copy replaces the pinned one until you reinstall.

## Use
```
.venv/bin/ammsim generate scenarios/demo.yaml --out runs/demo          # 30 days, ~4-5 min
.venv/bin/ammsim replay runs/demo --speed 600 --db runs/demo/live.sqlite   # 10 simulated min per second
.venv/bin/streamlit run app/viewer.py -- --db runs/demo/live.sqlite
.venv/bin/ammsim describe --out PROCESS_DESCRIPTION.md
```
A run folder holds `historian.parquet`, `historian_60s.parquet`, `tags.csv`, `PROCESS_DESCRIPTION.md`, and
the answer key in `key/`. Give agents the folder without `key/`, or only the replay store.

Data exploration notebook (reads only the agent-facing files of a run folder, never `key/`):
```
.venv/bin/pip install -e ".[notebook]"
.venv/bin/jupyter lab notebooks/explore.ipynb     # set RUN_DIR in the first code cell
```
It maps artifacts and operator actions, computes physics and redundancy residuals, scores them against the first
days of the record and lists candidate abnormal windows to drill into.

From Python:
```python
from plantsim.historian import Historian
h = Historian("runs/demo/live.sqlite")
h.now(); h.query("PI-501", resample="5min"); h.events()
```

## Scenarios
YAML with `days`, `seed`, `faults` (types in `ammsim/scenario.py: FAULTS`), `actions` (operator entries such as
`TIC-302.SP` or `LIC-501.MODE`), `outages`, `stuck` and `spikes_per_day`. See `scenarios/demo.yaml`.

## Tests
```
.venv/bin/pytest            # fast suite (~80 s); run before every commit
.venv/bin/pytest -m slow    # limit cycle and 30-day runtime (~6 min); run before ticking a milestone
.venv/bin/pytest --update-golden tests/test_determinism.py   # after an intentional physics change
```
GitHub Actions (`.github/workflows/ci.yml`) installs from the pinned core tag and runs the fast and slow suites on
every push to main and pull request. PlantSimCore's CI also runs them against each core change.

## Docs
`docs/ARCHITECTURE.md`, `docs/PLAN.md` (milestones and status), `docs/references.md` (sources for every value),
`docs/decisions/` (ADRs), `CHANGELOG.md`.
