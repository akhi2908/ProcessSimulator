"""Liquid-phase equilibrium of carbamate dehydration (reaction 2), ideal mole-fraction basis.

All-liquid model with carbamate formation complete (Otsuka mechanism, as [OG22] and [IR93]'s all-liquid assumption):
per mole of CO2, at CO2 conversion X the liquid holds NH3 n-2, CARB 1-X, UREA X, H2O h+X; total n-1+h+X.
K = x_UREA x_H2O / x_CARB. Excess NH3 dilutes the liquid and so raises conversion; water lowers it.
"""

import math

from . import params as P


def _ratio(x, nc, hc):
    return x * (hc + x) / ((1 - x) * (nc - 1 + hc + x))


# [CAL] K at the design outlet temperature, from the design conversion and the assumed approach to equilibrium
K_REF = _ratio(P.X_CO2_DESIGN / P.APPROACH, P.NC_RATIO, P.HC_RATIO)


def k_eq(t_c):
    """Dehydration equilibrium constant (mole fractions); van 't Hoff with DH_DEHYD [WP-U]."""
    return K_REF * math.exp(-P.DH_DEHYD / P.R * (1 / (t_c + 273.15) - 1 / (P.T_OUT + 273.15)))


def x_eq(t, nc, hc):
    """Equilibrium CO2 conversion at t degC for feed ratios NH3/CO2 = nc, H2O/CO2 = hc (nc >= 2)."""
    k, lo, hi = k_eq(t), 0.0, 1.0
    for _ in range(100):
        mid = (lo + hi) / 2
        lo, hi = (mid, hi) if _ratio(mid, nc, hc) < k else (lo, mid)
    return (lo + hi) / 2


def driving_force(n, t_c):
    """x_CARB - x_UREA x_H2O / K for component amounts n (dict, any consistent unit)."""
    tot = sum(n[c] for c in P.COMP)
    return (n["CARB"] - n["UREA"] * n["H2O"] / tot / k_eq(t_c)) / tot
