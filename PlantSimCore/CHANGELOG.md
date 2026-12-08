# Changelog

## Unreleased
- Web app (ADR 0012): `plantsim serve site.sqlite` runs `plantsim.api` (FastAPI over the Historian client; the
  only write is `POST /api/commands` on a live site) and serves the React front end in `web/`. New
  `Historian.before(tag, t)`: the last stored point before t. Dependencies: fastapi, uvicorn (httpx for tests).
- Site viewer, for live stores: phase in the title, an operator entry form (sidebar; queues a command like
  `plantsim set`) and a Journal view (journal entries and command statuses).
- Trends (both viewers): units on the y-axis and one shared time axis per window; window Live (last N hours)
  or Fixed range (start/end, frozen from the window shown); y-axis Auto, Instrument range or Manual; CSV
  download of the shown tags and window. The window slider moved from the sidebar into the Trends view.
- Viewers open on Trends (view order Trends, P&ID, DCS, Physics). Site viewer: the Journal view is now Setpoint
  change, with the operator entry form (any unit's tags; moved from the sidebar) beside the commands and journal.

## 0.4.0 (2026-12-06, tag plantsim-v0.4.0)
- Live upgrades keep the history (ADR 0011): `plantsim live --upgrade` / `LiveSite(upgrade=True)`. New:
  `state/last_values.json`, optional `Plant.resume_from(values)`, `Generator(start_day=)`, key `upgrades` and
  `cut_by_upgrade`, journal `SITE` entries. `SQLiteWriter.open(fresh=False)` adds new tags and updates the site.
- Live mode refuses to resume with changed simulator code: a fingerprint of `plantsim` and each unit's package
  (comments and docstrings ignored) is kept in `state/code.json` and checked on resume, as the site file is. A
  checkpoint was plant state from the old code, so a resume could fail or mix two models in one store.
- Instruments are recalibrated every 60 days (ADR 0010): drift is reset, first between day 30 and 60 per tag, so
  runs of up to 30 days are unchanged and drift stays bounded in long live runs (a 6-month run had pinned
  AmmoniaSim's AI-103 at 0).
- Live mode (ADR 0008, 0009): `plantsim live live.yaml --out DIR` runs a site indefinitely in one process: a
  backfill (default 182.5 days, the first 7 quiet) as fast as possible, a catch-up, then real time; checkpoints
  every 10 simulated minutes and resumes with no gap or duplicate. `plantsim set` / `live.submit()` queue setpoint,
  mode and output changes (journal with user); `plantsim commands` lists them. `--until` (or `now`) and `--start`
  for long or fixed runs. `faultgen.Generator`: seeded random faults, distractor actions, outages, stuck readings
  and spikes, plus scripted events. Writer and inbox interfaces for consumers' own storage.
- Store layout (replay and live): `tags.instrument_class`; new tables `snapshot` and `journal` (empty after a
  replay). `Historian.phase()`, `Historian.journal()`; in a live store `latest()` reads the snapshot and `query()`
  ends with it. `historian.prefix_tags()`.
- Live mode, part 1 (ADR 0008): `historian.StreamCompressor` compresses data arriving in blocks to exactly the
  points batch `compress` stores; `Unit.actions` and fault `live` ranges for the live generator; a downstream
  plant's `feed(row)`. Interface version 0.4.0; units depend on `plantsim>=0.4,<0.5`.
- One repository, ProcessSimulator, for the core and its units (ADR 0007): units use the core from the same
  checkout; one CI workflow at the root; release tags are `plantsim-vX.Y.Z`.

## 0.3.0 (2026-12-02, tag plantsim-v0.3.0)
- Site historian (ADR 0006): `plantsim site-replay site.yaml --db site.sqlite` merges several units' runs into one
  live store, tags prefixed by unit (`AMM:PI-501`, `UREA:FI-101`); `Historian.site()`; a site viewer
  (`plantsim/app/site_viewer.py`) with each unit's P&ID, DCS and physics and trends across units. Single-unit
  `replay` unchanged. New console script `plantsim`.
- CI: the `units` job also runs UreaSim's fast and slow suites; AmmoniaSim's demo run is
  generated first, so UreaSim's coupled tests run end to end.

## 0.2.0 (2026-12-01, tag plantsim-v0.2.0)
- Downstream units (ADR 0004): a scenario's `upstream:` run folder feeds its true streams to
  `make_plant(..., streams=)`; coverage is checked and the answer key records the upstream scenario, seed and
  streams hash. Scenarios without `upstream` behave exactly as before (AmmoniaSim demo byte-identical).
- `scripts/test_units.sh`: a unit with no tests selected (pytest exit 5, e.g. no slow tests yet) passes.
- CI (GitHub Actions): core suite, and every unit's fast and slow suites against the same core.

## 0.1.1 (2026-12-01, tag plantsim-v0.1.1)
- Fix: `replay` now deletes the store's `-wal` and `-shm` files as well as the database. Stale ones left by a
  stopped replay, while a viewer still held the store open, made the next replay fail with "disk I/O error".

## 0.1.0 (2026-12-01, tag plantsim-v0.1.0)
- Extracted from AmmoniaSim v0.1 (bec27ca): tags, control, instruments, disturbances, scenario run loop, answer
  key, historian (artifacts, compression, grid, replay, client), description builder, CLI, Streamlit viewer, DCS
  rendering, P&ID primitives. AmmoniaSim outputs are byte-identical before and after.
- `Unit` interface; `InstrumentBank`, historian functions and the run loop take the unit's tag list.
- New `lab` instrument class (6-hourly grab sample, reporting delay per tag); lab tags get no spikes.
- The description lists only the instrument classes the unit uses.
- `plantsim.streams`: one-way coupling between units through true values in `key/site_streams.parquet`;
  `run(..., streams=rows)` collects one row per minute from `plant.streams()`.
- Toy one-tank unit and the core test suite; `scripts/test_units.sh`.
