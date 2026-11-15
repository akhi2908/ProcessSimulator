# Changelog

## Unreleased
- Viewer: P&ID tab (SVG) with equipment symbols, process and signal lines, and all 62 tags at their measurement
  points.
- Viewer: views chosen with a selector instead of tabs, so only the visible one refreshes (the page was
  overloading with every tab refreshing every 2 s).
- Fix: `Historian.events()` reported status tags re-stored after a DCS outage as operator entries; it now
  returns only real changes, and uses the (tag, ts) index (1 s -> 0.05 s).
- Viewer: DCS overview tab showing all 62 tags by process area, and a Physics tab with the generated process
  description. Trends moved to their own tab.

## 0.1.0 (unreleased)
- Ammonia synthesis loop model: 3-bed quench converter (Temkin-Pyzhev, numba), loop inventory, heat recovery,
  separator, recycle compressor; calibrated to Araujo & Skogestad (2008).
- Seven PI loops, valve positioners with stiction, instrument layer, disturbances.
- Five fault types, operator actions, outages, stuck readings and spikes; answer key per run.
- Historian: swinging-door compression, parquet batch output, SQLite WAL replay, read-only `Historian` client.
- Generated PROCESS_DESCRIPTION.md; Streamlit live viewer; test suite with fast and slow markers.
