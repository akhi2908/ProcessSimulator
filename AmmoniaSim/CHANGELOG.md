# Changelog

## 0.3.0 (2026-12-06, tag ammsim-v0.3.0)
- PROCESS_DESCRIPTION.md: transmitters are recalibrated every 60 days (PlantSimCore ADR 0010).
- Live mode (PlantSimCore ADR 0008): fault `live` ranges and `ACTIONS` (distractor menu) in `scenario.py`. The
  H2/N2 upset is limited to -0.05..-0.1 in live runs: stronger or longer upsets run the loop pressure to the
  transmitter limit. Slow test `test_live_ranges.py`: each fault at its largest live magnitude stays in range and
  the plant recovers.
- Depends on `plantsim>=0.4,<0.5` (live mode, PlantSimCore ADR 0008).

## 0.2.0 (2026-12-02, tag ammsim-v0.2.0)
- Depends on `plantsim>=0.3,<0.4` from `../PlantSimCore` in the same repo (PlantSimCore ADR 0007); CI runs
  from the repo root.
- CI (GitHub Actions): fast and slow suites.
- Core `plantsim` 0.1.1 (fixes `ammsim replay` failing with "disk I/O error" over a store a viewer still holds
  open).
- Demo scenario: cooler fouling magnitude 0.5 -> 0.15 of H-583 UA. At 0.5 the loop ran away to the 300 barg
  transmitter limit (separator 75 degC); at 0.15 PI-201 peaks at ~232 barg (normal 199-222) and the separator at
  ~49 degC, still clearly detectable. Slow suite now checks the demo keeps every measured tag off its range limits.
- Shared core: tags, control, instruments, disturbances, scenario run loop, historian, CLI, description
  builder, viewer and HMI primitives moved to `plantsim` (../PlantSimCore). `ammsim.unit.UNIT` describes this
  unit; fault mapping moved to `Plant.apply_faults`. No change in outputs.
- Coupling export: true makeup gas and NH3 product per minute in `key/site_streams.parquet`, the feed for UreaSim.
- Data exploration notebook `notebooks/explore.ipynb`: artifact map, operator actions, 29 physics/redundancy
  residuals, baseline z-scores, candidate windows and drill-down. `notebook` extra in pyproject.
- Viewer: P&ID tab (SVG) with equipment symbols, process and signal lines, and all 62 tags at their measurement
  points.
- Viewer: views chosen with a selector instead of tabs, so only the visible one refreshes (the page was
  overloading with every tab refreshing every 2 s).
- Fix: `Historian.events()` reported status tags re-stored after a DCS outage as operator entries; it now
  returns only real changes, and uses the (tag, ts) index (1 s -> 0.05 s).
- Viewer: DCS overview tab showing all 62 tags by process area, and a Physics tab with the generated process
  description. Trends moved to their own tab.

## 0.1.0 (2026-11-15, tag ammsim-v0.1.0)
- Ammonia synthesis loop model: 3-bed quench converter (Temkin-Pyzhev, numba), loop inventory, heat recovery,
  separator, recycle compressor; calibrated to Araujo & Skogestad (2008).
- Seven PI loops, valve positioners with stiction, instrument layer, disturbances.
- Five fault types, operator actions, outages, stuck readings and spikes; answer key per run.
- Historian: swinging-door compression, parquet batch output, SQLite WAL replay, read-only `Historian` client.
- Generated PROCESS_DESCRIPTION.md; Streamlit live viewer; test suite with fast and slow markers.
