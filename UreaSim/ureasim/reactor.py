"""Urea reactor, steady state: N_STAGES adiabatic liquid CSTRs in series ([SA02] structure).

Each stage first forms carbamate from all free CO2 (reaction 1, complete), then dehydrates carbamate to urea at
rate k2 * holdup * (x_CARB - x_UREA x_H2O / K) ([OG22] Eq. 15 form, per mole of liquid held). Flows in kmol/s.
"""

import math

from . import params as P
from . import thermo as T


def _f_co2_design():
    """kmol/s CO2 equivalent to the reactor at design: urea production / design conversion."""
    return P.UREA_T_D * 1000 / 24 / 3600 / P.MW["UREA"] / P.X_CO2_DESIGN


def _mass_per_co2(nc, hc):
    return nc * P.MW["NH3"] + P.MW["CO2"] + hc * P.MW["H2O"]  # kg per kmol CO2


# [CAL] Fraction of the feed CO2 not yet condensed to carbamate, so the adiabatic reactor rises from T_IN to T_OUT at
# the design conversion ([SA02]'s tuning procedure: adjust inlet carbamate to obtain an adiabatic reactor).
F_GAS = (_mass_per_co2(P.NC_RATIO, P.HC_RATIO) * P.CP_LIQ * (P.T_OUT - P.T_IN)
         + P.DH_DEHYD * 1e3 * P.X_CO2_DESIGN) / (-P.DH_CARB * 1e3)

# Liquid held per stage, from the design outlet molar flow and the residence time [OG22 Table 4]
HOLDUP_STAGE = (_f_co2_design() * (P.NC_RATIO - 1 + P.HC_RATIO + P.X_CO2_DESIGN) * P.TAU_H * 3600 / P.N_STAGES)


def design_feed(load=1.0, nc=P.NC_RATIO, hc=P.HC_RATIO):
    """Reactor feed (kmol/s by component) and its temperature, at a fraction `load` of design CO2."""
    f = _f_co2_design() * load
    carb = (1 - F_GAS) * f
    return {"NH3": nc * f - 2 * carb, "CO2": F_GAS * f, "H2O": hc * f, "CARB": carb, "UREA": 0.0}, P.T_IN


def k_rate(t_c, k_ref):
    """Dehydration rate constant, 1/s; Arrhenius about T_OUT with EA_DEHYD."""
    return k_ref * math.exp(-P.EA_DEHYD / P.R * (1 / (t_c + 273.15) - 1 / (P.T_OUT + 273.15)))


def stage(n_in, t_in, k_ref, holdup=HOLDUP_STAGE):
    n = dict(n_in)
    xi1 = min(n["CO2"], n["NH3"] / 2)               # reaction 1 to completion
    n["NH3"] -= 2 * xi1
    n["CO2"] -= xi1
    n["CARB"] += xi1
    mcp = sum(n[c] * P.MW[c] for c in P.COMP) * P.CP_LIQ                 # W/K
    t1 = t_in - P.DH_CARB * 1e3 * xi1 / mcp

    def after(xi):
        return {**n, "CARB": n["CARB"] - xi, "UREA": n["UREA"] + xi, "H2O": n["H2O"] + xi}

    def temp(xi):
        return t1 - P.DH_DEHYD * 1e3 * xi / mcp

    lo, hi = -min(n["UREA"], n["H2O"]), n["CARB"]
    for _ in range(100):
        xi = (lo + hi) / 2
        g = xi - k_rate(temp(xi), k_ref) * holdup * T.driving_force(after(xi), temp(xi))
        lo, hi = (xi, hi) if g < 0 else (lo, xi)
    xi = (lo + hi) / 2
    return after(xi), temp(xi)


def run(feed, t_in, k_ref=None):
    """Outlet flows (kmol/s) and the stage temperatures (degC, bottom to top)."""
    k_ref = K2_REF if k_ref is None else k_ref
    n, t, temps = feed, t_in, []
    for _ in range(P.N_STAGES):
        n, t = stage(n, t, k_ref)
        temps.append(t)
    return n, temps


def _calibrate_k2():
    feed, t_in = design_feed()
    lo, hi = -8.0, 2.0                               # log10 of k2, 1/s
    for _ in range(60):
        mid = (lo + hi) / 2
        x = run(feed, t_in, 10 ** mid)[0]["UREA"] / _f_co2_design()
        lo, hi = (mid, hi) if x < P.X_CO2_DESIGN else (lo, mid)
    return 10 ** ((lo + hi) / 2)


K2_REF = _calibrate_k2()  # [CAL] 1/s at T_OUT, so the design reactor reaches X_CO2_DESIGN
