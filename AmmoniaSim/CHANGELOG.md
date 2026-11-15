# Changelog

## 0.1.0 (unreleased)
- Ammonia synthesis loop model: 3-bed quench converter (Temkin-Pyzhev, numba), loop inventory, heat recovery,
  separator, recycle compressor; calibrated to Araujo & Skogestad (2008).
- Seven PI loops, valve positioners with stiction, instrument layer, disturbances.
- Five fault types, operator actions, outages, stuck readings and spikes; answer key per run.
- Historian: swinging-door compression, parquet batch output, SQLite WAL replay, read-only `Historian` client.
- Generated PROCESS_DESCRIPTION.md; Streamlit live viewer; test suite with fast and slow markers.
