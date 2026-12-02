# 0013: Fault models and the NH3 flow loop

**Context.** Milestone 6 needs the five v0.1 faults (docs/PLAN.md). Three needed model pieces: no NH3 flowmeter was
in a control loop (ADR 0012 drove the NH3 valve directly), the CO2 compressor had twice its design flow in hand so
a capacity loss never showed, and there was no biuret.
**Decision.** NH3 now has a flow loop, FIC-102, whose remote setpoint is the design NH3/CO2 ratio x FI-101 x
AIC-201.OP / 50 (same ratio feedforward as ADR 0012, now through a flowmeter). The compressor's capacity is capped at
CO2_COMP_MAX = 1.1 x design. Biuret in the melt is proportional to evaporator residence and Arrhenius in temperature
(EA_BIURET 100 kJ/mol, 0.8 wt% at design), reported by a lab tag AI-702 (6 h samples, 1.5 h delay). All [ASM].
Faults act through `Inputs` factors (stripper, condenser UA, compressor capacity, evaporator residence) or an
instrument bias (FIC-102.PV), as in AmmoniaSim.
**Consequences.** A meter bias is hidden from N/C by the analyzer trim; its evidence is the shifted trim and NH3/CO2
ratio. Condenser fouling up to ~15 % is absorbed by a lower drum pressure; beyond that PV-401 saturates, synthesis
pressure rises and the reactor runs hotter (the uncondensed gas condenses in the reactor). `test_faults.py`.
