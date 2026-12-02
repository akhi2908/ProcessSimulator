# 0001: Separate repository

**Context.** The simulator was inspired by the third-party HistorianRCA benchmark, which ships data only.
**Decision.** AmmoniaSim is its own repo, next to HistorianRCA. Nothing new goes into HistorianRCA.
**Consequences.** HistorianRCA stays the upstream's; no code here depends on it. Its conventions (long-format
historian, quality codes, swinging-door compression) are reimplemented here, not imported.
