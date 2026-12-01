# PlantSimCore plan and status

Milestones are ticked only when their tests pass, with the commit that delivered them.

## Part A: extraction from AmmoniaSim
- [ ] A0. Scaffold: repo, pyproject, docs, ADRs 0001-0004, toy unit. `pytest` runs.
- [ ] A1. Tags, control, instruments, disturbances in the core; AmmoniaSim imports them.
- [ ] A2. Scenario run loop (fault mapping in the unit's `Plant.apply_faults`) and historian in the core.
- [ ] A3. Description builder, CLI, viewer, DCS rendering and P&ID primitives in the core; `scripts/test_units.sh`.
      Check for A1-A3: core suite passes; AmmoniaSim suite (fast and slow) passes; AmmoniaSim run data, answer
      key, description, DCS and P&ID renders byte-identical to 9417e2d; golden snapshot unchanged.

## Part B: coupling streams
- [ ] B1. `plantsim.streams` (write/read `key/site_streams.parquet`, start and length checks); AmmoniaSim
      `Plant.streams()`. Streams tests; AmmoniaSim golden unchanged. (No `site_demo.yaml`: AmmoniaSim's demo
      already has a makeup rate cut, days 14.5-15.2, which is the upstream event for the urea demo.)

## Later
- Pin units to core git tags once a remote exists; CI running the core suite and `test_units.sh`.
- A merged site historian (several units in one store).
