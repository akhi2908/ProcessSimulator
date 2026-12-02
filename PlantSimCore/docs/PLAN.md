# PlantSimCore plan and status

Milestones are ticked only when their tests pass, with the commit that delivered them.

## Part A: extraction from AmmoniaSim
- [x] A0. Scaffold: repo, pyproject, docs, ADRs 0001-0004, toy unit. `pytest` runs. (cf62591)
- [x] A1. Tags, control, instruments, disturbances in the core; AmmoniaSim imports them.
- [x] A2. Scenario run loop (fault mapping in the unit's `Plant.apply_faults`) and historian in the core.
- [x] A3. Description builder, CLI, viewer, DCS rendering and P&ID primitives in the core; `scripts/test_units.sh`.
      Check for A1-A3: core suite passes; AmmoniaSim suite (fast and slow) passes; AmmoniaSim run data, answer
      key, description, DCS and P&ID renders byte-identical to 9417e2d; golden snapshot unchanged.
      A1-A3: cf62591 (AmmoniaSim e439951). Checked 2026-12-01: core 30 passed, AmmoniaSim 42 fast + 3 slow
      passed, 30-day demo run files and five DCS/P&ID renders byte-identical to 9417e2d.

## Part B: coupling streams
- [x] B1. `plantsim.streams` (write/read `key/site_streams.parquet`, start and length checks); AmmoniaSim
      `Plant.streams()`. Streams tests; AmmoniaSim golden unchanged. (No `site_demo.yaml`: AmmoniaSim's demo
      already has a makeup rate cut, days 14.5-15.2, which is the upstream event for the urea demo.)
      (cf62591; AmmoniaSim e439951)
- [x] B2. Downstream scenarios: `upstream:` field; streams passed to `make_plant(..., streams=)`; answer key
      records the upstream run (scenario, seed, streams SHA-256). Streams tests; AmmoniaSim demo byte-identical. (5748e20)

## Part C: releases
- [x] C1. Tag `v0.1.0`; units pin it (ADR 0005). Check: a fresh clone of AmmoniaSim installs without the
      sibling folder and its fast suite passes. (6f5f719 = v0.1.0; AmmoniaSim 9cd2dc4: fresh clone + new venv
      installed plantsim from the tag, 42 passed)
- [x] C2. CI: core suite, and `test_units.sh` (fast and slow) with AmmoniaSim checked out beside the core. Check:
      first runs green on GitHub. (f411382; Actions run 46742108369: core 32 s, units 2 m 9 s)

- [x] C3. CI also runs UreaSim's suites (fast and slow), with AmmoniaSim's 30-day demo generated first as UreaSim's
      upstream. Check: first run green on GitHub. (c3d8f0d; Actions run 46948554412: core 34 passed;
      units AmmoniaSim 42 + 4 slow, UreaSim 55 + 11 slow, none skipped; 6 m 31 s)

## Part D: site
- [x] D1. Site historian (ADR 0006): `plantsim site-replay site.yaml` merges several units' runs into one store with
      unit-prefixed tags; site viewer. Check: `test_site.py`; the AmmoniaSim + UreaSim demo runs merge and every view
      renders for both units. (92be798; demo site: 128 tags, 3.27 M points, merged in 12 s;
      all 8 unit views render)

## Later
