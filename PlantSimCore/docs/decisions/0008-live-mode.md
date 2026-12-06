# 0008: Live mode: an always-running site, with history from a backfill

**Context.** A downstream consumer (PlantMind, `docs/requests/ProcessSimulator-live-mode.md` at the repo root)
needs one site that runs all the time, with months of history from day one, random faults and setpoint input.
Batch `generate` holds a whole run in memory and `replay` only streams a finished run (ROADMAP item 1, option B).
**Decision.** `plantsim live` steps every unit of a site in one process, upstream first, feeding each downstream
plant the upstream `streams()` every minute through `Plant.feed(row)`. One loop runs three phases: a backfill as
fast as possible from now minus `backfill_days` (default 182.5, the first `quiet_days` = 7 with no events), a
catch-up to the wall clock, then real time. Events come from a seeded generator (`plantsim.faultgen`) over the
units' fault ranges and action menus, plus an optional script. Points are compressed as they arrive
(`StreamCompressor`, identical to batch `compress`) and passed to a writer (ADR 0009). State is checkpointed so a
restart resumes with no gap or duplicate. The answer key grows in `key/`; checkpoints stay in `state/`.
**Consequences.** Batch `generate` and `replay` are unchanged. Units add `feed()` (downstream), fault `live`
ranges and an `actions` menu; the core interface version becomes 0.4. Long runs (years) use the same engine with
`--until`, since it never holds a whole run in memory.
