# 0003: Storage inherited from the core

**Context.** AmmoniaSim ADR 0003 chose SQLite WAL for the live store and parquet for batch output; DuckDB is not a store.
**Decision.** UreaSim uses the core's historian unchanged: `historian.parquet`, `historian_60s.parquet`, `tags.csv`,
`live.sqlite` by `replay`.
**Consequences.** Run folders of both units have the same layout, which a merged site historian can build on.
