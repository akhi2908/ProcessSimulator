# 0011: CO2 taken on suction pressure; CO2 per makeup H2 is stoichiometric

**Context.** Coupled to AmmoniaSim (ADR 0007), CO2 supply is the limiting feed and varies with the front end. A fixed
CO2 flow controller (milestone 3's FIC-101) cannot follow it, and ADR 0007's "literature ratio" was not found.
**Decision.** CO2 arrives in a compressor suction header; PIC-100 holds suction pressure with the compressor
capacity, so the plant takes whatever CO2 arrives and vents only above P_CO2_VENT. AIC-201 then trims NH3 to the new
CO2 rate from storage. Available CO2 = 0.25 x makeup H2, the CH4 + 2 H2O -> CO2 + 4 H2 stoichiometry; at
AmmoniaSim's design makeup it supplies 2,200 t/d of urea within 0.3 %.
**Consequences.** Upstream rate changes reach urea at once through CO2; the NH3 surplus accumulates in storage
(LI-100; about +1 %/day of a 40,000 t tank). A real front end yields more CO2 per H2 than stoichiometry.
