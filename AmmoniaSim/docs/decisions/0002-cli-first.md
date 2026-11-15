# 0002: CLI first; MCP and REST later

**Context.** Many agents will be built on the data, but the first need is datasets and a live feed.
**Decision.** v0.1 is a Python package with a CLI (`generate`, `replay`, `describe`). MCP and REST are
thin wrappers over the `Historian` client, added when an agent needs them.
**Consequences.** Agents for now read parquet files or the SQLite store through `ammsim.historian.Historian`.
