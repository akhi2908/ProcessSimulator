# AmmoniaSim v0.1 plan and status

Milestones are ticked only when their tests pass, with the commit that delivered them.

- [x] 0. Scaffold: repo, venv, pyproject, docs, ADRs 0001-0006. `pytest` and `ammsim --help` run. (3cefca9)
- [x] 1. Thermo and converter match AS08 Table 1 (bed temperatures within 3 K, outlet NH3 within 0.005); (3cefca9)
      no cell beyond equilibrium. `test_thermo.py`, `test_steady_state.py`
- [x] 2. Closed loop: 24 h holds every setpoint; N, H, C and Ar atom balances close to 0.1 %. (3cefca9)
      `test_closed_loop.py`, `test_balances.py`
- [x] 3. Dynamics: sustained limit cycle at reduced activity, stable at design. `test_limit_cycle.py` (slow) (3cefca9)
- [x] 4. Historian: deterministic per seed; reads capped at now(); ~15x compression. `test_determinism.py`, (3cefca9)
      `test_historian_client.py`, `test_compression.py`
- [x] 5. Faults move their evidence tags in the expected direction. `test_faults.py` (3cefca9)
- [x] 6. Description: every tag documented; physics template verbatim. `test_describe.py` (3cefca9)
- [x] 7. Viewer renders against a store. `test_viewer.py`; manual check: replay at 600x and watch trends update (3cefca9)
- [x] 8. 30-day generate under 10 min (measured 4.4 min). `test_runtime.py` (slow) (3cefca9)
- [x] 9. Viewer tabs: DCS overview showing every tag (PV/SP/OP/MODE faceplates, bad quality and MAN highlighted)
      and a Physics tab rendering the generated process description. `test_dcs.py`, `test_viewer.py` (bc8997c)
- [x] 10. P&ID tab: equipment, process lines, control valves and every tag as an ISA bubble at its measurement
      point with live values. Views switch with a selector so only one renders per refresh. `test_pid.py`,
      `test_viewer.py` (bc8997c)
- [x] 11. Data exploration notebook `notebooks/explore.ipynb` (after HistorianRCA's starter): runs end to end on
      the demo run; never reads `key/`. `test_notebook.py`; manual check: `jupyter nbconvert --execute` (e439951)
- [x] 12. Shared core: unit-agnostic code moved to `plantsim` (../PlantSimCore); AmmoniaSim is a `Unit`.
      Outputs byte-identical to before (run data, answer key, description, DCS and P&ID renders); golden
      snapshot unchanged; full suite incl. slow passes. Generic tests (control, instruments, compression,
      historian client on a toy unit) now live in the core. (e439951)
      Checked 2026-12-01: 30-day demo generated at 9417e2d and at e439951; every run file byte-identical
      (only `key/site_streams.parquet` new); DCS and P&ID renders byte-identical for five value sets.
- [x] 13. Coupling export: `Plant.streams()` written to `key/site_streams.parquet` once per minute for UreaSim;
      not in the live store; outputs otherwise byte-identical. `test_streams.py`. The demo's makeup cut
      (days 14.5-15.2) is the upstream event for the urea demo, so no separate site scenario was added. (e439951)
- [x] 14. CI: GitHub Actions installs from the pinned core tag and runs the fast and slow suites. Check: first
      run green on GitHub. (9e4e603; Actions run 46742109913, 2 m 23 s)
- [x] Blind review of a 30-day run by an ammonia engineer before any dataset is shared. **Waived 2026-12-01,
      not performed** (no reviewer available). Datasets have not had an expert realism check. The one known issue (loop
      pressure pinned at the 300 barg limit during the demo's cooler fouling) was fixed by lowering the demo's
      fouling magnitude to 0.15; `test_runtime.py` (slow) now guards range limits on the demo.

## Changes from the approved plan
- **No chiller; separator on cooling water.** The AS08 flowsheet cools with water only (separator ~40 degC).
  The "chiller capacity loss" fault became **cooling-water fouling of H-583**.
- **Purge fault dropped.** In AS08 the purge is ~4 kmol/h and inerts leave mainly dissolved in the liquid
  NH3, so a purge meter error barely shows. Replaced by **oxygenate slip in the makeup gas** (temporary
  bed-1 poisoning) and a **makeup H2/N2 upset**. A **separator level transmitter bias** fault was added.
- **Loop H2/N2 ratio controller AIC-502 added.** H2 and N2 are consumed at exactly 3:1, so without it the loop
  ratio drifts and the converter extinguishes within hours.
- **No pressure controller or anti-surge loop.** Following AS08 mode I, pressure floats with the conversion
  balance and compressor speed is an operator setpoint.
- **Converter outlet is 26 % NH3, not 15-20 %.** AS08 recycles 13.6 % NH3 from a 40 degC separator.
- **numba added** for the converter kernel and the compression loop (30 days: ~4 min instead of ~30 min).
- **Kinetic activity factor calibrated** (150 instead of 4.75); see docs/references.md.
- Fast suite takes ~80 s rather than the targeted ~60 s, mostly the five fault runs.

## Later
- MCP server over `Historian`; REST/streaming if a multi-user service is needed.
- True live mode (simulate in real time and accept operator inputs).
- Front end (reformer, shift, CO2 removal, methanator). Urea: UreaSim (../UreaSim), coupled one way to this unit.
- More fault types: catalyst ageing, preheater fouling, compressor faults, analyzer faults.
