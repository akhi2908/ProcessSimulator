"""Kinetics, equilibrium and property correlations."""
import math

from numba import njit

from . import params as P

_K1_PRE, _K1_E, _KM1_PRE, _KM1_E, _R = P.K1_PRE, P.K1_E, P.KM1_PRE, P.KM1_E, P.R
_RHO_CAT = P.RHO_CAT


@njit(cache=False)  # cache off: constants come from params.py, which numba does not track
def rate(t_k, p_n2, p_h2, p_nh3, f_act):
    """Temkin-Pyzhev NH3 formation rate, kmol NH3 / (kg cat . h) [AS08 eq 2-3].

    Partial pressures in bar. f_act is the catalyst activity multiplier (F_ACTIVITY x any deactivation).
    """
    p_nh3 = max(p_nh3, 1e-3)
    p_h2 = max(p_h2, 1e-3)
    k1 = _K1_PRE * math.exp(-_K1_E / (_R * t_k))
    km1 = _KM1_PRE * math.exp(-_KM1_E / (_R * t_k))
    return 2.0 * f_act / _RHO_CAT * (k1 * p_n2 * p_h2 ** 1.5 / p_nh3 - km1 * p_nh3 / p_h2 ** 1.5)


@njit(cache=False)  # cache off: constants come from params.py, which numba does not track
def kp_kinetic(t_k):
    """Equilibrium constant implied by the rate law, Kp = pNH3 / (pN2^0.5 pH2^1.5), bar^-1."""
    return math.sqrt(_K1_PRE / _KM1_PRE * math.exp((_KM1_E - _K1_E) / (_R * t_k)))


def kp_gillespie_beattie(t_k):
    """Literature Kp for 1/2 N2 + 3/2 H2 = NH3 (Gillespie & Beattie 1930), atm^-1. Used only as a check."""
    log10 = (2250.322 / t_k - 0.85340 - 1.51049 * math.log10(t_k)
             - 25.8987e-5 * t_k + 14.8961e-8 * t_k ** 2)
    return 10 ** log10


def y_nh3_equilibrium(t_k, p_bar, y_h2_n2_ratio=3.0, y_inert=0.0):
    """Equilibrium NH3 mole fraction for a given H2/N2 ratio and inert fraction (ideal gas, kinetic Kp)."""
    kp = kp_kinetic(t_k)
    lo, hi = 0.0, 1.0 - y_inert
    for _ in range(60):  # bisection on y_NH3
        y = 0.5 * (lo + hi)
        rest = 1.0 - y_inert - y
        y_n2 = rest / (1.0 + y_h2_n2_ratio)
        y_h2 = rest - y_n2
        q = y * p_bar / (math.sqrt(y_n2 * p_bar) * (y_h2 * p_bar) ** 1.5) if y_n2 > 0 and y_h2 > 0 else 1e9
        lo, hi = (y, hi) if q < kp else (lo, y)
    return 0.5 * (lo + hi)


def psat_nh3(t_c):
    """NH3 vapour pressure, bar (NIST Antoine, 239-371 K)."""
    return 10 ** (4.4854 - 926.132 / (t_c + 273.15 - 32.98))
