"""Design basis and constants for the urea synthesis section. One place for every number.

Sources (see docs/references.md):
  [SA02] Satyro et al., "Modeling Urea Processes" (cheresources.com), quoting EFMA (1995) for the CO2-stripping
         process: ~140 bar, 180-185 degC, NH3/CO2 2.95, CO2 conversion ~60 %, NH3 conversion 41 %.
  [OG22] Ortiz Guzman & Bueno Lazo, Open Chemistry 20 (2022) 424-430: Stamicarbon reactor 166 degC (Table 2),
         183 degC maximum (Table 3), residence time 0.42 h (Table 4); rate form Eq. 15.
  [WP-U] Wikipedia "Urea", citing Meessen (Ullmann's, 2012) and Brouwer (2009): heats of reaction.
  [YA75] Yazhari (1975) OSU MS thesis p. 40, citing Kucheryavi & Zinovev: reactor-effluent liquid cp.
  [ADR]  Project decision (docs/decisions).
  [CAL]  Calibrated in ureasim.thermo / ureasim.reactor so the design point is reproduced.
  [ASM]  Assumed: no open source found. Listed in docs/references.md, to be replaced when a source is read.
"""

R = 8.314  # J/mol.K

# Components, in this order everywhere. CARB = ammonium carbamate NH2COONH4.
COMP = ("NH3", "CO2", "H2O", "CARB", "UREA")
MW = {"NH3": 17.031, "CO2": 44.010, "H2O": 18.015, "CARB": 78.071, "UREA": 60.056}  # kg/kmol
ATOMS = {  # N, C, H, O per molecule
    "NH3": (1, 0, 3, 0), "CO2": (0, 1, 0, 2), "H2O": (0, 0, 2, 1), "CARB": (2, 1, 6, 2), "UREA": (2, 1, 4, 1)}

# --- Reactions [WP-U]
# (1) 2 NH3 + CO2 -> CARB, fast, taken as complete in the liquid (Otsuka mechanism; [OG22] sets k1 "large")
# (2) CARB <-> UREA + H2O, slow, equilibrium-limited
DH_CARB = -117.0e3                      # J/mol, reaction 1 (110 atm, 160 degC)
DH_DEHYD = 15.5e3                       # J/mol, reaction 2 (160-180 degC)

# --- Design point, CO2-stripping reactor
UREA_T_D = 2200.0                       # [ADR 0006] t/d urea, within the 2,000-2,400 t/d range
P_REACTOR = 140.0                       # bar [SA02]
NC_RATIO = 2.95                         # mol NH3 / mol CO2, reactor feed [SA02]
HC_RATIO = 0.45                         # [ASM] mol H2O / mol CO2, reactor feed
X_CO2_DESIGN = 0.60                     # CO2 conversion [SA02] "about 60 %"
X_NH3_DESIGN = 0.41                     # NH3 conversion [SA02], used only as a check
T_IN = 166.0                            # degC reactor bottom [OG22 Table 2]
T_OUT = 183.0                           # degC reactor top [OG22 Table 3], inside [SA02] 180-185
TAU_H = 0.42                            # h liquid residence time [OG22 Table 4]
N_STAGES = 3                            # CSTRs in series [SA02] "3 stages are often enough"
APPROACH = 0.95                         # [ASM] design X / equilibrium X at the outlet temperature. [SA02] (citing
                                        # Uchino): reactors with more than nine baffles approach equilibrium
EA_DEHYD = 60.0e3                       # [ASM] J/mol, activation energy of reaction 2
CP_LIQ = 1.58 * 4186.8                  # J/kg.K, 1.58 Btu/lb.F reactor-effluent liquid [YA75]

# --- HP stripper, carbamate condenser, scrubber
STRIP_EFF = 0.80                        # [ASM] share of reactor-outlet carbamate decomposed in the HP stripper
STRIP_DECOMP_SHARE = 0.75               # [SA02] share of stripper heat consumed by carbamate decomposition

# --- Dynamic plant (milestone 3). [IF97] = IAPWS-IF97 steam tables; [NIST] = NIST WebBook water Antoine
#     constants (Liu & Lindsay, 379-573 K). Sizes and time constants are [ASM]: no open source.
DT = 10.0                               # s, DCS scan and integration step
P_DRUM = 4.5                            # bar a, condenser steam drum ([SA02] "4.5 bar steam"; absolute is [ASM])
P_STEAM_HDR = 3.5                       # [ASM] bar a, LP steam header the drum exports to
H_FG_LP = 2.12e6                        # J/kg, latent heat at 4.5 bar [IF97]
P_HP_STEAM = 20.0                       # [ASM] bar a, stripper heating steam
H_FG_HP = 1.89e6                        # J/kg, latent heat at 20 bar [IF97]
DT_DP_COND = 1.0                        # [ASM] K/bar, rise of the carbamate condensing temperature with pressure
TAU_GAS = 60.0                          # [ASM] s, residence of uncondensed gas in the HP gas space at design throughput
DRUM_TAU = 60.0                         # [ASM] s, steam drum pressure time constant at design
STRIP_MAX = 0.98                        # [ASM] largest share of carbamate the stripper can decompose
P_LP = 4.0                              # bar, LP decomposition [SA02]
MELT_WT = 99.7                          # wt% urea in the melt [SA02]
T_EVAP = 140.0                          # [ASM] degC, final evaporator
T_EVAP_FEED = 130.0                     # [ASM] degC, urea solution to the evaporator
H_FG_EV = 2.145e6                       # J/kg, water latent heat at 140 degC [IF97]
CP_SOL = 2.5e3                          # [ASM] J/kg.K, urea solution and melt
EVAP_HOLD_KG = 5000.0                   # [ASM] kg, evaporator liquid holdup
VAC_TAU = 30.0                          # [ASM] s, evaporator pressure time constant at design
HOLD_S = {"stripper": 600.0, "carbamate_tank": 1800.0, "urea_tank": 1800.0}  # [ASM] s of design flow at 50 % level

# --- Feeds from AmmoniaSim (milestone 5, ADR 0007 / 0011)
CO2_PER_H2 = 0.25                       # mol CO2 per mol makeup H2: CH4 + 2 H2O -> CO2 + 4 H2 (steam reforming plus
                                        # water-gas shift), the stoichiometric minimum for a natural-gas front end
P_CO2_HDR = 1.5                         # [ASM] bar a, CO2 compressor suction header
P_CO2_VENT = 1.8                        # [ASM] bar a, header vent opens above this
TAU_CO2_HDR = 60.0                      # [ASM] s, header pressure time constant at design
NH3_STORE_CAP_T = 40000.0               # [ASM] t, NH3 storage capacity
NH3_STORE_T0 = 15000.0                  # [ASM] t, NH3 in storage at the start of a run
# NH3 export by ship (ADR 0014): surplus NH3 leaves storage in ship loads
NH3_SHIP_START = 0.80                   # [ASM] storage fraction at which a ship starts loading
NH3_SHIP_PARCEL_T = 15000.0             # [ASM] t, one ship's cargo
NH3_SHIP_RATE_TH = 600.0                # [ASM] t/h, loading rate
NH3_SHIP_MIN = 0.10                     # [ASM] storage fraction below which loading stops early

# --- Faults (milestone 6)
CO2_COMP_MAX = 1.10                     # [ASM] CO2 compressor capacity / design flow (guide vanes fully open)
BIURET_WT = 0.8                         # [ASM] wt% biuret in the melt at design (typical CO2-stripping melt)
EA_BIURET = 100e3                       # [ASM] J/mol, biuret formation: rate about doubles per 10 K near 140 degC
