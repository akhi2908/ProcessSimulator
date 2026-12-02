# 0003: SQLite (WAL) live store, parquet batch files

**Context.** The live store needs one writer and many concurrent readers in separate processes. DuckDB allows
either one read-write process or many read-only ones, not both at once.
**Decision.** Batch datasets are parquet (long format plus a 1-minute grid). Replay writes to SQLite in WAL
mode. DuckDB is not used as a store; it can still be used to query the parquet files.
**Consequences.** No server to run. Moving to a networked historian later only changes the `Historian` client.
