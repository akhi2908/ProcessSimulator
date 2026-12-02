# 0009: Reactor calibrated from open sources, with stated assumptions

**Context.** The papers with tabulated HP-loop data ([ZH05], [IS93]) are paywalled, and the open-access ones
([OJ24], Meessen 2014) refuse automated downloads. Decided 2026-12-01 to go ahead without them.
**Decision.** All-liquid reactor: carbamate formation complete, dehydration in 3 adiabatic CSTRs with an
ideal mole-fraction equilibrium. The design point ([SA02]: N/C 2.95, ~60 % CO2 conversion; [OG22]: 166 to 183 degC,
0.42 h) fixes three calibrated values: inlet uncondensed CO2, the equilibrium constant and the rate constant.
Three values have no source and are marked [ASM] in params.py: H2O/CO2 0.45, approach to equilibrium 0.95,
dehydration activation energy 60 kJ/mol. Milestone 2 adds a fourth: HP stripper decomposes 80 % of the
reactor-outlet carbamate.
**Consequences.** The design point and the trend directions are tested; the size of off-design responses rests on
the [ASM] values and is not validated. When a source for any [ASM] value is read, replace it and recalibrate.
