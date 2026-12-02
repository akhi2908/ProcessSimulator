# 0012: Load-change dynamics: NH3/CO2 ratio feedforward and throughput-scaled gas space

**Context.** Milestone 4 ramped CO2 to 70 % load. Two model defects showed: N/C swung 2.5-3.4 on the ramps
because NH3 followed CO2 only through the slow, delayed N/C analyzer loop; and the reactor ran 13 K hot at
turndown because the uncondensed gas leaving the HP gas space was fixed by pressure, not by throughput.
**Decision.** NH3 is ratioed to the measured CO2 flow (FV-102 demand = AIC-201 output x FI-101 / design CO2;
since ADR 0013 through the NH3 flow loop FIC-102),
as in real plants: the analyzer trims the ratio. The gas-space residence time is TAU_GAS at design throughput and
scales inversely with the liquid throughput through the condenser, since the gas leaves with the condensate.
Stripper steam stays a fixed flow (FIC-301), so the stripper is over-steamed at turndown.
**Consequences.** On a 1 h ramp to 70 % and back, N/C stays within 0.1 of 2.95, reactor outlet within 2 K of
183 degC; urea settles within 2 h. The design point is unchanged. `test_dynamics.py` (slow).
