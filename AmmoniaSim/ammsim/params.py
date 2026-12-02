"""Design basis and constants for the ammonia synthesis loop. One place for every number.

Sources (see docs/references.md):
  [MS98] Morud & Skogestad (1998), AIChE J. 44(4) 888-895, Appendix "Data for the Model".
  [AS08] Araujo & Skogestad (2008), Comput. Chem. Eng. 32, 2920-2932, eqs (2)-(3) and Table 1.
  [CAL]  Calibrated in this project so the nominal steady state matches [AS08] Table 1.
"""

import math

R = 8.314  # J/mol.K

# Components, in this order everywhere
COMP = ("H2", "N2", "NH3", "CH4", "Ar")
MW = {"H2": 2.016, "N2": 28.014, "NH3": 17.031, "CH4": 16.043, "Ar": 39.948}  # kg/kmol
NU = {"H2": -1.5, "N2": -0.5, "NH3": 1.0, "CH4": 0.0, "Ar": 0.0}  # per kmol NH3 formed

# --- Kinetics, Temkin-Pyzhev [AS08 eq 2-3]
K1_PRE, K1_E = 1.79e4, 87_090.0         # forward, J/mol
KM1_PRE, KM1_E = 2.75e16, 198_464.0     # reverse, J/mol
F_ACTIVITY = 150.0                      # [CAL] activity multiplier. [MS98]/[AS08] use 4.75 with their own
                                        # rate basis; with this cell model 4.75 cannot ignite bed 1, and ~150
                                        # reproduces the [AS08] bed temperatures (see docs/references.md)
RHO_CAT = 2200.0                        # kg/m3 bulk density [MS98]

# --- Converter [MS98 Appendix]
BED_VOLUME = (6.69, 9.63, 15.2)         # m3
CELLS_PER_BED = 10
CP_CAT = 1100.0                         # J/kg.K
CP_GAS = 3230.0                         # J/kg.K, ideal-gas mixture cp of the [AS08] loop gas at ~400 degC
                                        # ([MS98] use 3500 for their gas, which has no inerts)
DH_RX = 3.19e6                          # J/kg NH3, -dH at ~450 degC (54.3 kJ/mol; [MS98] use 2.7e6)

# --- Nominal loop operating point [AS08 Table 1]
FEED_KMOLH = 8218.57                    # fresh makeup gas
FEED_Y = {"H2": 0.7450, "N2": 0.2486, "NH3": 0.0, "CH4": 0.0033, "Ar": 0.0030}
RECYCLE_KMOLH = 40573.8                 # converter feed (stream 1)
LOOP_Y = {"H2": 0.624, "N2": 0.183, "NH3": 0.136, "CH4": 0.033, "Ar": 0.023}
QUENCH_FRAC = (0.230, 0.139, 0.127)     # split to quench 1..3 [AS08 Table 5]; rest to preheater
T_CONV_FEED = 231.7                     # degC, stream 1
P_SEP = 195.3                           # bar, separator (stream 21)
DP_CONV = 8.7                           # bar, compressor discharge minus separator (stream 23 vs 21)
T_SEP = 40.4                            # degC
PURGE_KMOLH = 4.257
LIQUID_KMOLH = 4172.14                  # stream 25, 0.969 mol NH3
LIQUID_DISSOLVED = {"H2": 57.707, "N2": 21.261, "CH4": 26.97, "Ar": 24.547}  # kmol/h in stream 25

# Nominal temperatures used for calibration and tests [AS08 Table 1], degC
AS08_TEMPS = {"preheat_out": 340.1, "bed1_in": 306.3, "bed1_out": 456.2, "bed2_in": 420.1,
              "bed2_out": 452.1, "bed3_in": 423.9, "bed3_out": 449.3, "preheater_hot_out": 394.4,
              "steamgen_out": 296.9, "interchanger_hot_out": 107.6, "cooler_out": 27.1}
AS08_CONV_OUT_NH3 = 0.262               # mol fraction, stream 15

# --- Heat exchangers
UA_PREHEAT = 536.0 * 283.0              # W/K feed-effluent preheater H-502 [MS98]
T_STEAM = 143.6                         # degC, LP steam saturation in H-501 [AS08 stream 31]
T_CW_NOMINAL = 15.0                     # degC cooling water supply [AS08 stream 32]
CW_FLOW_KGH = 700_000.0                 # cooling water to H-583, at maximum [AS08 eq 9]
T_COMP_RISE = 7.6                       # K, recycle compressor temperature rise [AS08 stream 23 vs 22]

# [CAL] derived from AS08 Table 1 temperatures (constant-temperature sink / cold-side effectiveness)
_T = AS08_TEMPS
NTU_STEAMGEN = math.log((_T["preheater_hot_out"] - T_STEAM) / (_T["steamgen_out"] - T_STEAM))
_T_IC_COLD_IN = T_SEP + T_COMP_RISE
EFF_INTERCHANGER = (T_CONV_FEED - _T_IC_COLD_IN) / (_T["steamgen_out"] - _T_IC_COLD_IN)
EFF_COOLER = (_T["interchanger_hot_out"] - _T["cooler_out"]) / (_T["interchanger_hot_out"] - T_CW_NOMINAL)
SEP_MIX_DT = T_SEP - _T["cooler_out"]   # K, fresh-feed mixing and condensation offset at the separator


def _psat_nh3_bar(t_c):  # duplicated from thermo to keep params import-free
    return 10 ** (4.4854 - 926.132 / (t_c + 273.15 - 32.98))


_X_NH3_LIQ = 0.969                      # [AS08 stream 25]
SEP_K_NH3 = LOOP_Y["NH3"] / (_X_NH3_LIQ * _psat_nh3_bar(T_SEP) / P_SEP)  # real-gas enhancement over Raoult
_L_NH3 = LIQUID_KMOLH - sum(LIQUID_DISSOLVED.values())
HENRY = {c: LIQUID_DISSOLVED[c] / (_L_NH3 * LOOP_Y[c] * P_SEP) for c in LIQUID_DISSOLVED}  # kmol/kmol NH3/bar

# --- Loop inventory and liquid
LOOP_VOLUME_EFF = 160.0                 # m3 effective gas volume (gives ~5 min pressure time constant)
T_LOOP_EFF = 450.0                      # K, effective mean gas temperature for P = N R T / V
SEP_LIQ_VOLUME = 40.0                   # m3 separator liquid volume at 100 % level
LIQ_MOLAR_VOLUME = 17.031 / 600.0 / 1000.0  # m3/mol, liquid NH3 at ~40 degC

# Converter feed-temperature lag (interchanger metal), s
TAU_CONV_FEED = 300.0

# --- Simulation
DT = 10.0                               # s, DCS scan and integration step
