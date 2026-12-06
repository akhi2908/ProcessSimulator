# UreaSim v0.1 plan and status

Milestones are ticked only when their tests pass, with the commit that delivered them.

Approved 2026-12-01 with the defaults: CO2-stripping process, scope to urea melt (no finishing), most of
AmmoniaSim's NH3 to urea with the surplus to storage, five faults below.

- [x] 0. Scaffold: package and venv on `plantsim` 0.2, docs, ADRs 0001-0008, CI. `pytest` runs locally and on
      GitHub. (b53c048; b0a1471)
- [x] 1. Literature check, then thermo and reactor: confirm a source with tabulated plant or design data (see
      docs/references.md); steady-state reactor matches it (conversion and outlet temperature within tolerances
      stated in the test). `test_thermo.py`, `test_reactor.py`
      (d6fe09d; open sources only, three assumed values, ADR 0009)
- [x] 2. Synthesis loop steady state: reactor, HP stripper, HP carbamate condenser, HP scrubber converge; N, C, H
      and O atom balances close to 0.1 %. `test_loop.py`, `test_balances.py` (1af9c3f)
- [x] 3. Closed loop: LP recirculation and vacuum evaporation to melt; PI loops (N/C ratio, pressures, stripper
      steam, LP steam drum, levels, vacuum); 24 h holds every setpoint. `UNIT` defined; `ureasim --help` runs.
      `test_closed_loop.py` (d7f0c3d)
- [x] 4. Dynamics: realistic response to a load change; stable at design and at turndown. `test_dynamics.py` (slow)
      (d7fff73; NH3/CO2 ratio feedforward, throughput-scaled gas space, ADR 0012)
- [x] 5. Coupling: runs from an AmmoniaSim run's `key/site_streams.parquet` via `upstream:`; NH3 surplus to the
      storage tank; CO2 from the makeup H2 proxy (ADR 0007); the AmmoniaSim demo's makeup cut (days 14.5-15.2)
      propagates. `test_coupling.py` (85a1ee6)
- [x] 6. Faults move their evidence tags in the expected direction; answer key. `test_faults.py` (15ae4e0;
      NH3 flow loop FIC-102, compressor capacity limit, biuret and lab tag AI-702, ADR 0013)
- [x] 7. Description and HMI: generated PROCESS_DESCRIPTION.md (fixed physics template), DCS overview and P&ID
      layouts, Streamlit viewer through `plantsim.app.viewer`. `test_describe.py`, `test_dcs.py`, `test_pid.py` (5f0e35f; plus `test_viewer.py`)
- [x] 8. 30-day coupled demo: generates in under 10 min; no measured tag pinned at a range limit (as AmmoniaSim's
      guard). `test_runtime.py` (slow) (9c6395b; about 30 s)
- [x] 9. CI runs UreaSim's suites against the core (the `units` job). (f9632fe; UreaSim 55 fast + 11 slow
      passed, the coupled tests against a fresh AmmoniaSim demo run)
- [x] 10. Live mode (PlantSimCore ADR 0008): fault `live` ranges and `ACTIONS`; `sites/live.yaml`; NH3 export by ship
      (ADR 0014, FI-105) so storage stays in range over months. Check: `test_live_ranges.py`, `test_live_site.py`,
      the ship-loading test; a 6-month live history keeps every tag off its range limits. (7a17dd7 and the
      following commit; UreaSim 59 fast + 20 slow passed; 6-month run: LI-100 37-81 %, no tag pinned)

## Faults (v0.1)
1. HP stripper efficiency loss (tube fouling / poor liquid distribution).
2. HP carbamate condenser fouling (lower drum pressure; once PV-401 saturates, higher synthesis pressure and a
   hotter reactor, ADR 0013).
3. NH3 feed flowmeter bias (instrument fault: the N/C trim AIC-201 hides it; FIC-102 reads high against CO2).
4. CO2 compressor capacity loss.
5. Biuret excursion from the evaporator (high temperature / long residence; visible in lab results).
Plus the upstream AmmoniaSim event, operator actions and the core's data artifacts.

## Main risk
Milestone 1. The candidate sources exist (docs/references.md), but their tables are behind publisher paywalls. If no
usable tabulated data can be obtained, fall back to textbook equilibrium data with a simpler reactor model, or
narrow v0.1 to the synthesis loop.

## Later
- Stripper steam is a fixed flow (FIC-301), not ratioed to CO2, so the stripper is over-steamed at turndown
  (decomposition 0.98 at 70 % load against 0.80 at design). A steam/CO2 ratio would save HP steam.
- Biuret consumes urea and releases NH3 (2 urea -> biuret + NH3); not in the mass balance, and biuret forms only
  in the evaporator.
- Two-stage evaporation (one stage reaches the melt in v0.1).
- HP loop simplifications (milestone 2): no inerts or passivation air, so the scrubber has no reactor vent to
  scrub; condenser duty counts carbamate formation only; no water stripped; no urea hydrolysis in the stripper.
- Replace the three [ASM] reactor values (ADR 0009) from Meessen 2014 / [OJ24] when the PDFs are available.
- Reactor temperature profile: all uncondensed CO2 condenses in the bottom stage, so it peaks at ~187 degC and
  cools to 183 degC at the top; real reactors rise along the length ([OG22] Fig. 1). Spread condensation over stages.
- Granulation / prilling.
- A urea exploration notebook (like AmmoniaSim's `notebooks/explore.ipynb`).
