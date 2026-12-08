# PlantSimCore plan and status

Milestones are ticked only when their tests pass, with the commit that delivered them.

## Part A: extraction from AmmoniaSim
- [x] A0. Scaffold: repo, pyproject, docs, ADRs 0001-0004, toy unit. `pytest` runs. (dcdd777)
- [x] A1. Tags, control, instruments, disturbances in the core; AmmoniaSim imports them.
- [x] A2. Scenario run loop (fault mapping in the unit's `Plant.apply_faults`) and historian in the core.
- [x] A3. Description builder, CLI, viewer, DCS rendering and P&ID primitives in the core; `scripts/test_units.sh`.
      Check for A1-A3: core suite passes; AmmoniaSim suite (fast and slow) passes; AmmoniaSim run data, answer
      key, description, DCS and P&ID renders byte-identical to bec27ca; golden snapshot unchanged.
      A1-A3: dcdd777 (AmmoniaSim 16c0d31). Checked 2026-12-01: core 30 passed, AmmoniaSim 42 fast + 3 slow
      passed, 30-day demo run files and five DCS/P&ID renders byte-identical to bec27ca.

## Part B: coupling streams
- [x] B1. `plantsim.streams` (write/read `key/site_streams.parquet`, start and length checks); AmmoniaSim
      `Plant.streams()`. Streams tests; AmmoniaSim golden unchanged. (No `site_demo.yaml`: AmmoniaSim's demo
      already has a makeup rate cut, days 14.5-15.2, which is the upstream event for the urea demo.)
      (dcdd777; AmmoniaSim 16c0d31)
- [x] B2. Downstream scenarios: `upstream:` field; streams passed to `make_plant(..., streams=)`; answer key
      records the upstream run (scenario, seed, streams SHA-256). Streams tests; AmmoniaSim demo byte-identical. (afba1d3)

## Part C: releases
- [x] C1. Release tags (`plantsim-v0.1.0` onward); AmmoniaSim installs a tagged core. (d8066de; AmmoniaSim
      ef4786a: new venv, 42 passed). Since ADR 0007 units use the core from the same checkout.
- [x] C2. CI: core suite, and `test_units.sh` (fast and slow) for AmmoniaSim. Check: first runs green on
      GitHub. (c47b4f0; core 32 s, units 2 m 9 s)

- [x] C3. CI also runs UreaSim's suites (fast and slow), with AmmoniaSim's 30-day demo generated first as UreaSim's
      upstream. Check: first run green on GitHub. (f9632fe; core 34 passed;
      units AmmoniaSim 42 + 4 slow, UreaSim 55 + 11 slow, none skipped; 6 m 31 s)

## Part D: site
- [x] D1. Site historian (ADR 0006): `plantsim site-replay site.yaml` merges several units' runs into one store with
      unit-prefixed tags; site viewer. Check: `test_site.py`; the AmmoniaSim + UreaSim demo runs merge and every view
      renders for both units. (a01d54e; demo site: 128 tags, 3.27 M points, merged in 12 s;
      all 8 unit views render)

## Part E: live mode (ADR 0008, 0009; ROADMAP item 1)
- [x] E1. `StreamCompressor` (live compression in blocks) equal to batch `compress`; downstream `Plant.feed(row)`
      (UreaSim, toy unit); `Unit.actions`; core 0.4.0. Check: streamed points equal batch points; feeding each
      minute equals the batch streams; batch outputs unchanged.
- [x] E2. Fault generator (`plantsim.faultgen`): fault `live` ranges and `actions` menus in both units; quiet
      start; seeded. Check: reproducible for a seed; quiet days empty; no overlap in a unit; each fault type at
      its largest magnitude leaves the plant stable and it recovers.
- [x] E3. Live engine and SQLite writer (`plantsim live`): backfill, catch-up, real time; snapshot table; growing
      answer key. Check: a live run with a fixed script stores the same points as batch `generate`; phases and
      key; store has no key content.
- [x] E4. Checkpoint and restart. Check: a run stopped and resumed stores exactly the points of an uninterrupted
      run.
- [x] E5. Setpoint input (`plantsim set`, inbox, journal). Check: a setpoint change moves the process; rejected
      commands are logged with a reason; replayed after a restart.
- [x] E6. Docs for consumers (AGENTS.md, `docs/live-mode.md`), ADRs, and the acceptance runs: 6 months of history
      ending at now, first 7 days quiet, smooth join to live; restart; 7+ days of events.
      E1-E5 (7a17dd7): core 61 passed (streamed = batch points; scripted live run = batch `generate`
      point for point; backfill-to-real-time and crash-restart runs identical to uninterrupted ones; commands);
      AmmoniaSim and UreaSim fault ranges at their largest magnitude stay in range and recover; UreaSim 14-day live
      site test. Real site: 60 days of backfill in 3 min 24 s (6.6 M points, 72 B/point); a real-time run took a
      setpoint at the next scan and resumed after SIGTERM and 6 minutes down with no gap or duplicate.
      E6 (476b1f5): the first 6-month run found storage filling (UreaSim ADR 0014: NH3 export by ship,
      FI-105) and AMM:AI-103 drifting to 0 (ADR 0010: recalibration every 60 days). Rerun with both: 182.5 days
      of history to now, 20 M points, 1.46 GB, no duplicates; first event on day 8; FIC-102.SP every 10 s across
      backfill, catch-up and live; no measured tag at a range limit (LI-100 37-81 %, AI-103 0.5-17 ppm); faults
      36 % (AMM) and 42 % (UREA) of the time, ~120 distractor actions per unit. Backfill took 11.5 min on one run
      and 2 h 40 min on another on the same machine (cause not found; the log has no wall-clock times).

- [x] E7. Upgrades keep the history (ADR 0011): the resume refuses changed code (`state/code.json`);
      `plantsim live --upgrade` continues with new code from the last checkpoint; users' setpoints and
      `Plant.resume_from` carry over; UreaSim carries the NH3 inventory. Check: `test_live.py` (refused resume,
      history kept point for point to the seam, key and journal marks, setpoints and state carried, normal
      resume after); the 6-month store upgraded with no duplicate and no tag stepping more than 3.2 % of span
      (without the carry-over LI-100 stepped 15 %). Core 67, AmmoniaSim 44 + 10 slow, UreaSim 59 + 20 slow passed.

## Part F: web app (ADR 0012)
- [x] F1 (88ff976). API (`plantsim.api`, `plantsim serve`) over the Historian client; `Historian.before`. Check:
      `tests/test_api.py` (same data as the client, thinning, layouts, commands only on a live site).
- [x] F2 (88ff976). Front end (`web/`): Trends (key values, tag rail, live or fixed window, y-axis modes, CSV, operator
      entry markers), Tags, Setpoint change, P&ID, DCS, Physics; customer branding. Check: `npm test`, type check
      and build in CI; every view loaded against a live site store with no console errors. Core 75, AmmoniaSim 44,
      UreaSim 59, web 9 passed.
- [ ] F3. Retire the Streamlit viewers once the web app covers them (single-unit stores as one-unit sites).

## Later
