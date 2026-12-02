# 0006: Site historian: several units' runs in one store, tags prefixed by unit

**Context.** Coupled units (ammonia feeding urea) should be investigated together, as one plant historian, so an
agent can follow an event across units. Their tag names collide (FI-101, LIC-501, NODE-A are in both).
**Decision.** `plantsim site-replay site.yaml` merges the runs named in a site file into one SQLite store, every
tag, loop and DCS node prefixed by the unit (`AMM:PI-501`, `UREA:FI-101`). The store's meta table keeps a site
record: unit prefixes, titles, app folders and each run's PROCESS_DESCRIPTION.md; key/ folders are never read.
`app/site_viewer.py` shows one unit's P&ID, DCS and physics at a time (loading the unit's dcs.py and pid.py by path,
so the unit package need not be installed) and trends across all units. Single-unit `replay` is unchanged.
**Consequences.** Agents use the same `Historian` client; a site store is recognised by `Historian.site()`. Batch
files (historian.parquet) stay per unit. The units share a clock only if their scenarios start together, as a
downstream run's does.
