# Changelog

## Unreleased
- Milestone 2: HP loop steady state (`loop.py`): stripper, scrubber and carbamate condenser around the reactor;
  converges at 70-110 % load; atom balances close. One more assumed value (stripper efficiency). `test_loop.py`,
  `test_balances.py`.
- Milestone 1: reactor thermo and steady-state model (`params.py`, `thermo.py`, `reactor.py`) calibrated to the
  open-source CO2-stripping design point; three values assumed (ADR 0009). `test_thermo.py`, `test_reactor.py`.
- Scaffold: repo, `plantsim` pinned to v0.2.0, docs (plan, architecture, references), ADRs 0001-0008, CI.
