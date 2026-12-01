# UreaSim

Simulated plant-historian data from a generic urea plant (CO2 stripping), downstream of
[AmmoniaSim](https://github.com/akhi2908/AmmoniaSim), for building and testing root cause analysis and other process
agents. Built on the shared core [PlantSimCore](https://github.com/akhi2908/PlantSimCore). Not modelled on any real
plant or licensor's design.

**Status: scaffold.** The model is being built milestone by milestone; see `docs/PLAN.md`.

## Setup
```
python3 -m venv .venv
.venv/bin/pip install -e ".[test]"
```
This installs `plantsim` from the tag pinned in `pyproject.toml`. When changing the core as well, check it out
next to this repo and run `.venv/bin/pip install -e ../PlantSimCore` afterwards.

## Tests
```
.venv/bin/pytest
```
GitHub Actions (`.github/workflows/ci.yml`) runs the suite on every push to main and pull request.

## Docs
`docs/ARCHITECTURE.md`, `docs/PLAN.md` (milestones and status), `docs/references.md` (sources for every value),
`docs/decisions/` (ADRs), `CHANGELOG.md`.
