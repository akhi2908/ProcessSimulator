# 0009: The live store is a data contract; other systems plug in a writer and an inbox

**Context.** Live mode (ADR 0008) must serve this repo's own tools (Historian client, viewers) and consumers with
their own storage. PlantMind loads simulator data into its own TimescaleDB and does not want a shared SQLite file
across containers; the simulator must not depend on PlantMind or on any database but SQLite.
**Decision.** The engine hands data to a writer with four methods: `open(tags, site, start_ms, fresh)`,
`write(points, snapshot, journal, now_ms, phase)` (one transaction), `rollback(after_ms)` (delete everything newer;
used on restart) and `close()`. Commands come from an inbox with `pending()`, `mark(...)` and `handled_after(ms)`.
This repo ships `SQLiteWriter` (the store) and `SQLiteInbox` (`commands.sqlite`); a consumer writes its own in its
own repo. The SQLite layout (tables `points`, `snapshot`, `tags` with `instrument_class`, `meta`, `journal`) is
documented in `docs/live-mode.md` at the repo root and kept stable like the run folder.
**Consequences.** (ADR 0011: `open` with `fresh=False` also adds new tags and updates the site record.) No database code for other systems here. A consumer's writer must honour `rollback`, or restarts
leave duplicates. Changing the interface or the layout is a breaking change for consumers: flag it in the changelog
and `docs/live-mode.md`.
