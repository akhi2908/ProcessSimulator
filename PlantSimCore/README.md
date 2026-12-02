# PlantSimCore (`plantsim`)

Shared core for the plant historian simulators (AmmoniaSim, UreaSim, ...). A unit simulator supplies its
physics, plant wiring, tag list, fault types and HMI layouts; the core supplies everything else:

| Module | What it does |
|---|---|
| `plantsim.unit` | `Unit`: the one interface a simulator implements (tags, faults, scan, plant factory, description). |
| `plantsim.tags` | `Tag` and `loop_tags()` (PV, SP, OP, MODE for a controller). |
| `plantsim.control` | PI controller (velocity form, MAN/AUTO, clamped, bumpless) and valve positioner with stiction. |
| `plantsim.instruments` | Instrument classes (lag, coloured noise, quantization, drift, analyser and lab sampling) and `InstrumentBank`. |
| `plantsim.disturbances` | `OU` (Ornstein-Uhlenbeck) disturbance. |
| `plantsim.scenario` | YAML scenarios, fault shapes, `run(unit, scenario)`, answer key. |
| `plantsim.historian` | Artifacts (outages, stuck, spikes), swinging-door compression, 1-minute grid, SQLite WAL replay, read-only `Historian` client capped at `now()`. |
| `plantsim.describe` | `build(...)`: PROCESS_DESCRIPTION.md from a fixed physics template plus generated tables. |
| `plantsim.cli` | `make_cli(unit)`: `generate`, `replay`, `describe`. |
| `plantsim.site` | Site historian (ADR 0006): `plantsim site-replay site.yaml --db site.sqlite` merges several units' runs into one store, tags prefixed by unit (`AMM:PI-501`). |
| `plantsim.app` | Streamlit viewer (`viewer.main`), site viewer (`site_viewer.py`: one unit's P&ID/DCS at a time, trends across units), DCS overview rendering (`dcs`), P&ID primitives (`pid`). |

## Setup
```
python3 -m venv .venv
.venv/bin/pip install -e ".[test]"
```
Units pin a release tag in their pyproject (ADR 0005):
`plantsim @ git+https://github.com/akhi2908/PlantSimCore.git@v0.1.0`. While changing the core, install it
editable into the unit's venv instead: `pip install -e ../PlantSimCore`.

Release: set `version` in pyproject, update CHANGELOG, run `scripts/test_units.sh`, commit, then
`git tag vX.Y.Z && git push origin vX.Y.Z`, and bump the pin in each unit.

## Tests
```
.venv/bin/pytest              # core suite on a toy one-tank unit (~10 s)
scripts/test_units.sh         # every sibling unit's fast suite against this working copy; run before any core commit
scripts/test_units.sh -m slow # their slow suites
```
GitHub Actions (`.github/workflows/ci.yml`) runs the core suite, and AmmoniaSim's fast and slow suites against
the pushed core through `test_units.sh`, on every push to main, tag and pull request.

## Writing a unit
See `tests/toyunit.py` for the smallest complete example, and `docs/ARCHITECTURE.md` for the contract.
