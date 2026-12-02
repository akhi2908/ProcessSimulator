# Changelog

## Unreleased
- Milestone 5: coupling to AmmoniaSim. CO2 (0.25 x makeup H2) into a suction header held by PIC-100 (replaces
  FIC-101); NH3 product into storage (LI-100). The AmmoniaSim demo's makeup cut cuts urea from 2,201 to 2,050 t/d
  and recovers. ADR 0011. `test_coupling.py`.
- Milestone 3: dynamic plant (`process.py`, `plant.py`, `tags.py`) with 10 PI loops, LP section and vacuum
  evaporator to a 99.7 % melt; `UNIT` and the `ureasim` CLI (generate, replay, describe). ADR 0010.
  `test_closed_loop.py`, `test_cli.py`.
- Milestone 2: HP loop steady state (`loop.py`): stripper, scrubber and carbamate condenser around the reactor;
  converges at 70-110 % load; atom balances close. One more assumed value (stripper efficiency). `test_loop.py`,
  `test_balances.py`.
- Milestone 1: reactor thermo and steady-state model (`params.py`, `thermo.py`, `reactor.py`) calibrated to the
  open-source CO2-stripping design point; three values assumed (ADR 0009). `test_thermo.py`, `test_reactor.py`.
- Scaffold: repo, `plantsim` pinned to v0.2.0, docs (plan, architecture, references), ADRs 0001-0008, CI.
