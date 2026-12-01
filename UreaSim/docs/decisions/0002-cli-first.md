# 0002: CLI first, MCP/REST later

**Context.** Same as AmmoniaSim ADR 0002: the first consumers are batch datasets and a local viewer.
**Decision.** `ureasim generate | replay | describe` from `plantsim.cli.make_cli(UNIT)`; no server.
**Consequences.** Agents read the run folder or the SQLite replay store. An MCP server over `Historian` would come
from the core and serve every unit.
