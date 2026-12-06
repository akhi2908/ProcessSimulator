# Request: live mode for an always-running plant

From AJ, 3 Dec 2026. For the ProcessSimulator repo. This is ROADMAP item 1, option B, now decided.

## Why

PlantMind (a separate repo) will show customers one plant that runs all the time, like a real one. Visitors log in and see the plant as it is today, with its history. That needs the simulator to keep running indefinitely instead of producing fixed 30-day runs.

## What to build

1. **Live mode**: a `live` command that steps the two-plant site (AmmoniaSim feeding UreaSim each minute) in real time, indefinitely, in one process, and writes straight into a store as it goes.
2. **Fault generator**: introduces faults at random (type, magnitude, onset ramp, duration, spacing), plus operator-action distractors and data artifacts (outages, stuck values, spikes), so something is usually developing. It should be configurable and seedable.
3. **Setpoint input**: accepts setpoint, mode and output changes while running (the same tags scenario actions accept today), with a log of who changed what and when.
4. **Growing answer key**: `key/` is appended as faults happen. Keep it isolated as today; consumers must never need it.
5. **Restart safety**: after a crash or restart, it resumes from saved plant state, with no gap or duplicate data.

## History on day one (required)

Live mode starts with history already in place:

1. **Backfill**: before going live, run the site faster than real time for a configurable period (default 6 months), timestamped so it ends at the moment live mode starts, then continue in real time from the same plant state, with no gap or jump.
2. The backfill starts with at least 7 days of normal operation (no faults, no artifacts), since downstream baselines are learned from the start of the data.
3. The fault generator, data artifacts and operator actions run during the backfill as they do live, so the history contains past faults.
4. The answer key covers the backfill too.

## Questions to settle

- **Speed**: real time, or faster (for example, 1 hour of plant time per minute)?
- **Output**: keep the SQLite store and `Historian`, or also write somewhere other services can read without a shared file (PlantMind uses Postgres with TimescaleDB)?
- **Fault rate**: how often should faults occur, and should two ever overlap?
- **Multi-year runs and fault schedules**: also requested by PlantMind for long runs. Does the fault generator cover both?

## Done when

- The site runs for at least 7 days unattended, with faults, artifacts and operator actions occurring at random.
- A setpoint change sent while running visibly changes the process response.
- A restart resumes cleanly.
- A fresh start produces 6 months of history ending at "now", the first 7 days are fault-free, and the first live point continues smoothly from the last backfilled one.
- The existing batch `generate` and `replay` commands still work unchanged.
