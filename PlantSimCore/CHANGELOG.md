# Changelog

## Unreleased
- Moved into the ProcessSimulator repo with AmmoniaSim and UreaSim (ADR 0007, supersedes 0002 and 0005). Units
  use the core from the same checkout; CI moved to the repo root; release tags are now `plantsim-vX.Y.Z`.

## 0.3.0 (2026-12-02, tag v0.3.0)
- Site historian (ADR 0006): `plantsim site-replay site.yaml --db site.sqlite` merges several units' runs into one
  live store, tags prefixed by unit (`AMM:PI-501`, `UREA:FI-101`); `Historian.site()`; a site viewer
  (`plantsim/app/site_viewer.py`) with each unit's P&ID, DCS and physics and trends across units. Single-unit
  `replay` unchanged. New console script `plantsim`.
- CI: the `units` job also checks out UreaSim and runs its fast and slow suites; AmmoniaSim's demo run is
  generated first, so UreaSim's coupled tests run end to end.

## 0.2.0 (2026-12-01, tag v0.2.0)
- Downstream units (ADR 0004): a scenario's `upstream:` run folder feeds its true streams to
  `make_plant(..., streams=)`; coverage is checked and the answer key records the upstream scenario, seed and
  streams hash. Scenarios without `upstream` behave exactly as before (AmmoniaSim demo byte-identical).
- `scripts/test_units.sh`: a unit with no tests selected (pytest exit 5, e.g. no slow tests yet) passes.
- CI (GitHub Actions): core suite, and every unit's fast and slow suites against the pushed core.

## 0.1.1 (2026-12-01, tag v0.1.1)
- Fix: `replay` now deletes the store's `-wal` and `-shm` files as well as the database. Stale ones left by a
  stopped replay, while a viewer still held the store open, made the next replay fail with "disk I/O error".

## 0.1.0 (2026-12-01, tag v0.1.0)
- Extracted from AmmoniaSim v0.1 (9417e2d): tags, control, instruments, disturbances, scenario run loop, answer
  key, historian (artifacts, compression, grid, replay, client), description builder, CLI, Streamlit viewer, DCS
  rendering, P&ID primitives. AmmoniaSim outputs are byte-identical before and after.
- `Unit` interface; `InstrumentBank`, historian functions and the run loop take the unit's tag list.
- New `lab` instrument class (6-hourly grab sample, reporting delay per tag); lab tags get no spikes.
- The description lists only the instrument classes the unit uses.
- `plantsim.streams`: one-way coupling between units through true values in `key/site_streams.parquet`;
  `run(..., streams=rows)` collects one row per minute from `plant.streams()`.
- Toy one-tank unit and the core test suite; `scripts/test_units.sh`.
