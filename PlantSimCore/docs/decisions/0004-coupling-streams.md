# 0004: Coupling between units through true-value streams in key/

**Context.** Units feed each other (ammonia's NH3 and front-end rate feed urea). Measured historian data would
carry instrument faults into the downstream unit's physics; true values would reveal those faults to agents.
**Decision.** An upstream run writes the true values a downstream unit needs to `key/site_streams.parquet`.
A downstream scenario names the upstream run; the core checks start time and length.
**Consequences.** Coupling is one way and offline (upstream generated first). The streams stay behind the same
isolation as the answer key. Two-way coupling (shared steam) would need co-simulation; deferred.
