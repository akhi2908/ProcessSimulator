# References and where each value comes from

| Key | Source |
|---|---|
| [MS98] | J. C. Morud and S. Skogestad, "Analysis of instability in an industrial ammonia reactor", AIChE J. 44(4), 888-895 (1998). https://skoge.folk.ntnu.no/ammonia/amm-files/amm.pdf |
| [AS08] | A. Araujo and S. Skogestad, "Control structure design for the ammonia synthesis process", Comput. Chem. Eng. 32, 2920-2932 (2008). https://skoge.folk.ntnu.no/publications/2008/araujo_ammonia_cce/araujo_cace08.pdf |
| [GB30] | Gillespie and Beattie (1930) equilibrium constant correlation, used only as a check in `test_thermo.py`. |
| [NIST] | NIST Chemistry WebBook, ammonia Antoine coefficients (239-371 K). |

## Values in `ammsim/params.py`

| Value | Source | Note |
|---|---|---|
| Temkin-Pyzhev rate law and constants k1, k-1 | AS08 eq. 2-3 | Equilibrium is implied by the rate law; it agrees with GB30 within 1.2-1.4x (real-gas effects at 200 bar) |
| Bed volumes, catalyst density and heat capacity, cells per bed, preheater UA | MS98 Appendix | |
| Activity factor f = 150 | Calibrated | MS98 and AS08 use 4.75. With this cell model 4.75 cannot ignite bed 1 at the AS08 inlet temperature (max ~450 kmol/h NH3 in bed 1 vs ~2,700 needed); 150 reproduces the AS08 bed temperatures. MS98 also fitted f to plant data |
| Heat of reaction 3.19 MJ/kg, gas cp 3230 J/kg.K | Physical | ~54 kJ/mol at 450 degC; ideal-gas cp of the AS08 loop gas. MS98's 2.7 MJ/kg and 3500 J/kg.K (for a gas without inerts) gave a temperature rise per conversion ~25 % below AS08 |
| Makeup, recycle, quench split, pressures, temperatures, purge, liquid product, dissolved gases | AS08 Table 1 and 5 | |
| Steam generator NTU, interchanger and cooler effectiveness, separator mixing offset, separator NH3 enhancement factor, Henry coefficients | Calibrated | Derived in `params.py` directly from AS08 Table 1 temperatures and flows |
| Loop volume, separator volume, converter feed lag, controller tuning, H/N trim range | Engineering choice | Chosen for realistic time constants (loop pressure ~5 min, separator residence ~10 min) |

## Behaviour checked against the literature
- Converter steady state vs AS08 Table 1: `tests/test_steady_state.py`, `tests/reference/as08.yaml`.
- Limit cycle: MS98 report oscillations of 300-500 degC with a ~6-7 min period when reaction rates fall. This model
  is equilibrium-limited (stable) at design activity and oscillates (about 320-470 degC, ~4 min) when activity drops
  to one third: `tests/test_limit_cycle.py`, `tests/reference/ms98.yaml`. AS08 note that their Aspen model also did not
  oscillate at design.
