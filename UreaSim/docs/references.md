# References

Every literature source, and which `params.py` values and test reference values come from it. No value enters the
model until its source is listed here with the table or figure it comes from (ADR 0006).

## Candidates for milestone 1 (found 2026-12-01; full texts not yet obtained)

| Key | Source | What it may provide | Status |
|---|---|---|---|
| [IS93] | M. A. Isla, H. A. Irazoqui, C. M. Genoud, "Simulation of a Urea Synthesis Reactor. 1. Thermodynamic Framework", Ind. Eng. Chem. Res. 32 (1993) 2662-2670 | NH3-CO2-H2O-urea thermodynamic model; abstract reports agreement with production-scale plant data | Exists; paywalled |
| [IR93] | H. A. Irazoqui, M. A. Isla, "Simulation of a Urea Synthesis Reactor. 2. Reactor Model", Ind. Eng. Chem. Res. 32 (1993) 2671- | Reactor model (all-liquid assumption, coil countercurrent) | Exists; paywalled |
| [DE88] | M. Dente, S. Pierucci, A. Sogaro et al., "Simulation program for urea plants", Comput. Chem. Eng. 12 (1988) 389-400 | Steady-state models of reactor and CO2 stripper; HP loop case studies for both CO2- and NH3-stripping processes | Exists; paywalled; author list differs between listings |
| [ZH05] | X. Zhang et al., "Modeling and simulation of high-pressure urea synthesis loop", Comput. Chem. Eng. 29 (2005) 983-992 | Equilibrium-stage reactor and CO2 stripper; a table of simulated vs design data for the HP loop (flows by component, P, T) | Exists; paywalled; most promising for calibration |
| [HA05] | Hamidipour, Mostoufi, Sotudeh-Gharebagh, "Modeling the synthesis section of an industrial urea plant", Chem. Eng. J. (2005) | Industrial synthesis section model (ideal gas, Wilson liquid) | Cited by later work; not located directly |
| [OJ24] | Ojong, Akpa, Dagde, Amadi, "Rate expression model from thermodynamics application and optimal kinetic parameters determination for urea synthesis and production process", Results in Engineering 24 (2024) 102885, CC BY | Reactor rate expressions and kinetic parameters, validated against plant data | Open access, but ScienceDirect and the RGU repository refuse automated fetches (403); needs a browser download |

## Open sources read (2026-12-01, option 2: open sources only)

| Key | Source | What it gives | Usable for |
|---|---|---|---|
| [SA02] | M. A. Satyro, Y.-K. Li, R. K. Agarwal, O. J. Santollani, "Modeling Urea Processes: A New Thermodynamic Model and Software Integration Paradigm", Chemical Engineers' Resource Page, http://www.cheresources.com/ureamodeling.pdf | CO2-stripping design point quoted from EFMA (1995): about 140 bar, 180-185 °C, NH3/CO2 2.95, CO2 conversion about 60 %, NH3 conversion 41 %, 4.5 bar steam from carbamate condensation, 4 bar LP decomposition, 99.7 % melt. Trends: conversion rises with NH3/CO2 and temperature, falls with H2O/CO2. Reactor modelled as carbamate equilibrium plus kinetic dehydration CSTR stages ("3 stages are often enough"), kinetic volume tuned to one operating point. About 75 % of HP stripper heat goes to carbamate decomposition. | Design point, model structure, trend tests |
| [OG22] | R. Ortiz Guzmán, A. Bueno Lazo, "Simulation of a reactor considering the Stamicarbon, Snamprogetti, and Toyo patents for obtaining urea", Open Chemistry 20 (2022) 424-430, doi:10.1515/chem-2022-0157, CC BY 4.0 | Rate forms in mole fractions (Eqs. 14, 15); k1 large (carbamate at equilibrium); k2 "generally advisable to adjust ... to fit the plant data" (Eq. 16, garbled in text extraction). Simulated Stamicarbon reactor: 166 °C, 136.46 atm (Table 2), 183 °C maximum (Table 3). | Model structure; calibrating k2 is accepted practice |
| [WP-U] | Wikipedia, "Urea", Industrial production section, citing Meessen (Ullmann's 2012) and Brouwer (2009) | ΔH carbamate formation -117 kJ/mol (110 atm, 160 °C); ΔH dehydration +15.5 kJ/mol (160-180 °C); urea hydrolysis in the stripper; biuret suppressed by excess NH3, forms after the stripper until cooled | Heats of reaction (secondary source; primary Ullmann's) |
| [YA75] | F. Yazhari, "Simulation model of a total recycle urea process", MS thesis, Oregon State University (1975) | Plant reactor outlet vs model (Table 11.5: 49.801 % reported vs 49.273 % predicted CO2 conversion), but the reactor model is confidential and the plant is a conventional total-recycle process | Not used |

Not obtainable without a browser: Meessen, "Urea synthesis", Chem. Ing. Tech. 86 (2014) 2180-2189 (free to read, Wiley 403s automated clients);
Mavrovic 1971 equilibrium correlation (UreaKnowHow login); Inoue et al. 1972 (BCSJ).

## Used values (`ureasim/params.py`)

| Value | Source |
|---|---|
| P_REACTOR 140 bar, NC_RATIO 2.95, X_CO2_DESIGN 0.60, X_NH3_DESIGN 0.41 (check only), outlet range 180-185 degC | [SA02] p. 2 (quoting EFMA 1995) |
| N_STAGES 3; calibration by inlet carbamate and kinetic volume | [SA02] "Reactor Kinetic Model" and tuning sections |
| T_IN 166 degC, T_OUT 183 degC, TAU_H 0.42 h; rate form | [OG22] Tables 2-4, Eq. 15 |
| DH_CARB -117 kJ/mol, DH_DEHYD +15.5 kJ/mol | [WP-U] (primary: Meessen, Ullmann's 2012) |
| CP_LIQ 1.58 Btu/lb.F | [YA75] p. 40, citing Kucheryavi & Zinovev |
| UREA_T_D 2200 t/d | ADR 0006 |
| F_GAS, K_REF, K2_REF | Calibrated in code (thermo.py, reactor.py) to the design point |
| STRIP_DECOMP_SHARE 0.75; stripper as a component splitter; condenser as a conversion reactor | [SA02] "High Pressure Stripper Model", "High Pressure Condenser" |
| P_DRUM 4.5 bar, P_LP 4 bar, MELT_WT 99.7 wt% | [SA02] p. 2 |
| Latent heats H_FG_LP (4.5 bar), H_FG_HP (20 bar), H_FG_EV (140 degC) | IAPWS-IF97 steam tables |
| Water vapour pressure (Antoine 3.55959, 643.748, -198.043; 379-573 K) | NIST Chemistry WebBook, water (Liu & Lindsay) |
| Dynamic sizes and slopes: P_STEAM_HDR, P_HP_STEAM, DT_DP_COND, TAU_GAS, DRUM_TAU, STRIP_MAX, T_EVAP, T_EVAP_FEED, CP_SOL, EVAP_HOLD_KG, VAC_TAU, HOLD_S; ideal Raoult for melt water | **Assumed, no source** (ADR 0010, 0012) |
| CO2_PER_H2 0.25 mol/mol | Stoichiometry of steam reforming plus water-gas shift, CH4 + 2 H2O -> CO2 + 4 H2 (ADR 0011) |
| P_CO2_HDR, P_CO2_VENT, TAU_CO2_HDR, NH3_STORE_CAP_T, NH3_STORE_T0 | **Assumed, no source** (ADR 0011) |
| NH3_SHIP_START, NH3_SHIP_PARCEL_T, NH3_SHIP_RATE_TH, NH3_SHIP_MIN | **Assumed, no source** (ADR 0014): a mid-size gas carrier parcel and loading rate |
| CO2_COMP_MAX 1.1, BIURET_WT 0.8 wt%, EA_BIURET 100 kJ/mol | **Assumed, no source** (ADR 0013) |
| HC_RATIO 0.45, APPROACH 0.95, EA_DEHYD 60 kJ/mol, STRIP_EFF 0.80 | **Assumed, no source** (ADR 0009). Replace from Meessen 2014 or [OJ24] when read |
