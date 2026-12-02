# 0005: Answer key and upstream streams isolated from agent-facing data

**Context.** Faults, true values and the upstream run's true streams would give away the answers.
**Decision.** They live only in `key/`: `answer_key.json` (with the upstream run's scenario, seed and streams hash)
and, for an upstream run, `site_streams.parquet`. No agent-facing code reads `key/`.
**Consequences.** Agents get the run folder without `key/` or only the replay store. A cross-unit diagnosis must be
made from both units' measured data, as on a real site.
