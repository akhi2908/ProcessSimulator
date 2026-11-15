"""Three-bed quench converter, compiled with numba.

Morud & Skogestad (1998) cell model: catalyst temperature is the state of each cell, gas holdup is
neglected, and the gas leaves each cell at the catalyst temperature. Integrated with explicit Euler
substeps; the extent of reaction in each cell is capped at chemical equilibrium.
"""
import math

import numpy as np
from numba import njit

from . import params as P
from .thermo import kp_kinetic, rate

MW = np.array([P.MW[c] for c in P.COMP])
CELL_MASS = np.array([v * P.RHO_CAT / P.CELLS_PER_BED for v in P.BED_VOLUME])
DH_KMOL = P.DH_RX * P.MW["NH3"]  # J/kmol
CP_CAT, CP_GAS = P.CP_CAT, P.CP_GAS
N_CELLS = P.CELLS_PER_BED
SUBSTEP = 1.0  # s


@njit(cache=False)  # cache off: constants come from params.py, which numba does not track
def _x_equilibrium(h2, n2, nh3, tot, t_k, p_bar):
    """Extent (kmol/s) that brings the cell gas to equilibrium (Newton on ln Q)."""
    ln_kp = math.log(kp_kinetic(t_k))
    x_hi = 0.999 * min(h2 / 1.5, n2 / 0.5)
    x_lo = -0.999 * nh3
    x = 0.0
    for _ in range(6):
        a, b, c, t = nh3 + x, n2 - 0.5 * x, h2 - 1.5 * x, tot - x
        g = math.log(a) + math.log(t) - 0.5 * math.log(b) - 1.5 * math.log(c) - math.log(p_bar) - ln_kp
        dg = 1.0 / a - 1.0 / t + 0.25 / b + 2.25 / c
        x = min(x_hi, max(x_lo, x - g / dg))
    return x


@njit(cache=False)  # cache off: constants come from params.py, which numba does not track
def _bed(t_cat, f, t_gas, p_bar, dt, m_cell, f_act):
    """One explicit substep through one bed. f (kmol/s per component) is updated in place."""
    a = m_cell * CP_CAT
    for j in range(t_cat.shape[0]):
        tot = f[0] + f[1] + f[2] + f[3] + f[4]
        w = 0.0
        for i in range(5):
            w += f[i] * MW[i]
        t = t_cat[j]
        r = rate(t, f[1] / tot * p_bar, f[0] / tot * p_bar, f[2] / tot * p_bar, f_act) * m_cell / 3600.0
        x_eq = _x_equilibrium(f[0], f[1], f[2], tot, t, p_bar)
        x = min(r, x_eq) if x_eq > 0 else max(r, x_eq)
        t_cat[j] = t + dt / a * (w * CP_GAS * (t_gas - t) + DH_KMOL * x)
        f[0] -= 1.5 * x
        f[1] -= 0.5 * x
        f[2] += x
        t_gas = t_cat[j]
    return t_gas


@njit(cache=False)  # cache off: constants come from params.py, which numba does not track
def step(t_cat, f_rec, q, p_frac, t_feed, t_pre, p_bar, act, dt):
    """Advance the converter by dt seconds.

    t_cat: (3, N) catalyst temperatures, K (updated in place). f_rec: converter feed flows, kmol/s.
    q: quench fractions (3). p_frac: preheater fraction. t_feed, t_pre: quench and preheated gas, K.
    act: activity multiplier per bed (F_ACTIVITY x deactivation). Returns (t_in[3], t_out[3], f_out[5]).
    """
    n_sub = max(1, int(round(dt / SUBSTEP)))
    h = dt / n_sub
    t_in = np.zeros(3)
    t_out = np.zeros(3)
    f = np.zeros(5)
    for _ in range(n_sub):
        frac = p_frac + q[0]
        for i in range(5):
            f[i] = f_rec[i] * frac
        t_in[0] = (p_frac * t_pre + q[0] * t_feed) / frac
        t_out[0] = _bed(t_cat[0], f, t_in[0], p_bar, h, CELL_MASS[0], act[0])
        for b in range(1, 3):
            t_in[b] = (frac * t_out[b - 1] + q[b] * t_feed) / (frac + q[b])
            frac += q[b]
            for i in range(5):
                f[i] += f_rec[i] * q[b]
            t_out[b] = _bed(t_cat[b], f, t_in[b], p_bar, h, CELL_MASS[b], act[b])
    return t_in, t_out, f


def simulate_open_loop(p_bar, hours, f_act=P.F_ACTIVITY, t_feed=P.T_CONV_FEED, q=P.QUENCH_FRAC,
                       ua=P.UA_PREHEAT, t_cat=None, dt=10.0):
    """Converter plus preheater with fixed feed (the [MS98] setup): no loop, no controllers.
    Feed composition and flow are the [AS08] nominal values. Returns (t_cat, outlet temperature
    trace degC, last (t_in, t_out, f_out))."""
    from .loop import Loop

    t_cat = Loop().t_cat if t_cat is None else t_cat
    y = np.array([P.LOOP_Y[c] for c in P.COMP])
    f_rec = P.RECYCLE_KMOLH / 3600.0 * y
    w = float((f_rec * MW).sum())
    p_frac = 1.0 - sum(q)
    c_cold, c_hot = p_frac * w * CP_GAS, w * CP_GAS
    ntu, cr = ua / c_cold, c_cold / c_hot
    eff = (1 - math.exp(-ntu * (1 - cr))) / (1 - cr * math.exp(-ntu * (1 - cr)))
    t_out = t_cat[2, -1] - 273.15
    trace, last = [], None
    for _ in range(int(hours * 3600 / dt)):
        t_pre = t_feed + eff * (t_out - t_feed)
        last = step(t_cat, f_rec, np.array(q), p_frac, t_feed + 273.15, t_pre + 273.15, p_bar,
                    np.ones(3) * f_act, dt)
        t_out = last[1][2] - 273.15
        trace.append(t_out)
    return t_cat, np.array(trace), (t_pre, last)
