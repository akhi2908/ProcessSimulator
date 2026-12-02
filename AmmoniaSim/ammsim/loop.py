"""Ammonia synthesis loop process model.

Flowsheet: makeup gas -> separator; separator vapour (loop holdup) -> recycle compressor -> interchanger
-> converter feed, split to preheater H-502 and quench 1..3 -> 3 adiabatic beds -> H-502 hot side
-> steam generator H-501 -> interchanger hot side -> water cooler H-583 -> separator V-502.
"""
import math
from dataclasses import dataclass, field

import numpy as np

from . import converter, params as P
from .thermo import psat_nh3

C = P.COMP
I_H2, I_N2, I_NH3 = 0, 1, 2

# Nominal actuator positions (%) that give the [AS08] design flows
POS_NOM = {"quench": 50.0, "feed": 60.0, "purge": 50.0, "product": 50.0}
FEED_MAX = P.FEED_KMOLH / (POS_NOM["feed"] / 100)
PURGE_MAX = P.PURGE_KMOLH / (POS_NOM["purge"] / 100)
SPEED_NOM = 10_000.0              # rpm, recycle compressor
P_LETDOWN = 20.0                  # bar, product letdown pressure


@dataclass
class Inputs:
    """Actuator positions and boundary conditions for one step."""
    quench_pos: tuple = (50.0, 50.0, 50.0)   # TV-301..303 stem positions, %
    feed_pos: float = 60.0                    # FV-101, %
    purge_pos: float = 50.0                   # FV-503, %
    product_pos: float = 50.0                 # LV-501, %
    speed: float = SPEED_NOM                  # recycle compressor, rpm
    t_cw: float = P.T_CW_NOMINAL              # cooling water supply, degC
    feed_y: dict = field(default_factory=lambda: dict(P.FEED_Y))
    oxygenates_ppm: float = 2.0               # CO + CO2 in makeup gas
    cooler_ua_factor: float = 1.0             # 1 = clean


class Loop:
    def __init__(self):
        self.t_cat = np.array(self._initial_profile())  # K, (3, CELLS_PER_BED)
        n_tot = P.P_SEP * 1e5 * P.LOOP_VOLUME_EFF / (P.R * P.T_LOOP_EFF) / 1000.0  # kmol
        self.n = [n_tot * P.LOOP_Y[c] for c in C]       # loop gas holdup, kmol
        self.t_feed = P.T_CONV_FEED                     # degC, converter feed (after interchanger)
        self.liq_vol = 0.5 * P.SEP_LIQ_VOLUME           # m3
        self.theta = 0.0                                # bed-1 oxygenate poisoning coverage (0-1)
        self.out = {}

    @staticmethod
    def _initial_profile():
        prof = []
        for t_in, t_out in ((306.3, 456.2), (420.1, 452.1), (423.9, 449.3)):
            n = P.CELLS_PER_BED
            prof.append([273.15 + t_in + (t_out - t_in) * (1 - math.exp(-3 * (j + 1) / n)) / (1 - math.exp(-3))
                         for j in range(n)])
        return prof

    # ---------- whole loop ----------
    def step(self, u: Inputs, dt=P.DT):
        n_tot = sum(self.n)
        y = [ni / n_tot for ni in self.n]
        p_sep = n_tot * 1000.0 * P.R * P.T_LOOP_EFF / P.LOOP_VOLUME_EFF / 1e5
        f_rec = P.RECYCLE_KMOLH * u.speed / SPEED_NOM / 3600.0          # kmol/s
        dp = P.DP_CONV * (u.speed / SPEED_NOM) ** 2
        p_conv = p_sep + dp

        # split
        q = [P.QUENCH_FRAC[k] * u.quench_pos[k] / POS_NOM["quench"] for k in range(3)]
        p_frac = max(0.05, 1.0 - sum(q))
        # feed-effluent preheater (counterflow, no dynamics [MS98]); hot side = previous effluent
        t_out_prev = self.t_cat[2][-1] - 273.15
        w_tot = f_rec * sum(y[i] * P.MW[c] for i, c in enumerate(C))
        c_cold, c_hot = p_frac * w_tot * P.CP_GAS, w_tot * P.CP_GAS
        ntu, cr = P.UA_PREHEAT / c_cold, c_cold / c_hot
        if abs(1 - cr) < 1e-6:
            eff = ntu / (1 + ntu)
        else:
            eff = (1 - math.exp(-ntu * (1 - cr))) / (1 - cr * math.exp(-ntu * (1 - cr)))
        t_pre = self.t_feed + eff * (t_out_prev - self.t_feed)
        t_pre_hot_out = t_out_prev - eff * c_cold * (t_out_prev - self.t_feed) / c_hot

        # beds
        act = np.array([1.0 - self.theta, 1.0 - 0.3 * self.theta, 1.0]) * P.F_ACTIVITY
        f_in = np.array([f_rec * yi for yi in y])
        t_in_k, t_out_k, f = converter.step(self.t_cat, f_in, np.array(q), p_frac, self.t_feed + 273.15,
                                            t_pre + 273.15, p_conv, act, dt)
        t_in = [t - 273.15 for t in t_in_k]
        t_out = [t - 273.15 for t in t_out_k]
        f = list(f)
        xi = f[I_NH3] - f_rec * y[I_NH3]                                 # kmol/s NH3 formed
        f_eff = f

        # heat recovery train
        t_sg = P.T_STEAM + (t_pre_hot_out - P.T_STEAM) * math.exp(-P.NTU_STEAMGEN)
        q_sg = w_tot * P.CP_GAS * (t_pre_hot_out - t_sg)                  # W
        t_ic_cold_in = self._t_sep_prev() + P.T_COMP_RISE
        t_ic_target = t_ic_cold_in + P.EFF_INTERCHANGER * (t_sg - t_ic_cold_in)
        t_ic_hot_out = t_sg - (t_ic_target - t_ic_cold_in)
        self.t_feed += (t_ic_target - self.t_feed) * dt / P.TAU_CONV_FEED
        ntu_c = -math.log(1 - P.EFF_COOLER) * u.cooler_ua_factor
        eff_c = 1 - math.exp(-ntu_c)
        t_cool = t_ic_hot_out - eff_c * (t_ic_hot_out - u.t_cw)
        t_sep = t_cool + P.SEP_MIX_DT

        # separator flash
        feed = [FEED_MAX * u.feed_pos / 100.0 / 3600.0 * u.feed_y[c] for c in C]   # kmol/s
        g_in = [a + b for a, b in zip(f_eff, feed)]
        y_eq = min(0.99, P.SEP_K_NH3 * 0.969 * psat_nh3(t_sep) / p_sep)
        hs = sum(P.HENRY[c] * y[i] * p_sep for i, c in enumerate(C) if c in P.HENRY)
        l_nh3 = max(0.0, (g_in[I_NH3] - y_eq * sum(g_in)) / (1 - y_eq * (1 + hs)))
        liq = [l_nh3 * P.HENRY[c] * y[i] * p_sep if c in P.HENRY else 0.0 for i, c in enumerate(C)]
        liq[I_NH3] = l_nh3
        purge = PURGE_MAX * u.purge_pos / 100.0 / 3600.0
        draw = f_rec + purge
        for i in range(len(C)):
            self.n[i] = max(1e-6, self.n[i] + dt * (g_in[i] - liq[i] - draw * y[i]))

        # separator liquid
        l_tot = sum(liq)
        prod = (P.LIQUID_KMOLH / 3600.0) * u.product_pos / POS_NOM["product"] * math.sqrt(
            max(p_sep - P_LETDOWN, 0.0) / (P.P_SEP - P_LETDOWN))
        if self.liq_vol <= 0:
            prod = min(prod, l_tot)
        self.liq_vol = min(P.SEP_LIQ_VOLUME, max(0.0, self.liq_vol + dt * 1000 * P.LIQ_MOLAR_VOLUME * (l_tot - prod)))

        # cooler duty for CW return (sensible + NH3 condensation, 1.17 MJ/kg)
        q_cool = w_tot * P.CP_GAS * (t_ic_hot_out - t_cool) + l_nh3 * P.MW["NH3"] * 1.17e6
        t_cw_ret = u.t_cw + q_cool / (P.CW_FLOW_KGH / 3600.0 * 4180.0)

        # oxygenate poisoning of bed 1: fast adsorption, slower recovery
        theta_eq = u.oxygenates_ppm / (u.oxygenates_ppm + 40.0) - 2.0 / 42.0
        theta_eq = max(0.0, theta_eq)
        tau = 3600.0 if theta_eq > self.theta else 4 * 3600.0
        self.theta += (theta_eq - self.theta) * dt / tau

        feed_tot = sum(feed)
        self._t_sep = t_sep
        self.out = {
            "p_sep": p_sep, "p_conv": p_conv, "f_rec_kmolh": f_rec * 3600, "w_rec_th": w_tot * 3.6,
            "t_conv_feed": self.t_feed, "t_preheat_out": t_pre, "t_bed_in": t_in, "t_bed_out": t_out,
            "t_bed_mid": [self.t_cat[b][P.CELLS_PER_BED // 2 - 1] - 273.15 for b in range(3)],
            "t_preheat_hot_out": t_pre_hot_out, "t_steamgen_out": t_sg, "steam_th": q_sg / 2.133e6 * 3.6,
            "t_ic_hot_out": t_ic_hot_out, "t_cool_out": t_cool, "t_cw_ret": t_cw_ret, "t_cw": u.t_cw,
            "t_sep": t_sep, "level_pct": 100 * self.liq_vol / P.SEP_LIQ_VOLUME,
            "y_loop": y, "y_conv_out_nh3": f_eff[I_NH3] / sum(f_eff), "xi_kmolh": xi * 3600,
            "feed_kmolh": feed_tot * 3600, "feed_th": sum(feed[i] * P.MW[c] for i, c in enumerate(C)) * 3.6,
            "feed_hn": u.feed_y["H2"] / u.feed_y["N2"], "feed_inerts_pct": 100 * (u.feed_y["CH4"] + u.feed_y["Ar"]),
            "feed_oxygenates_ppm": u.oxygenates_ppm,
            "product_th": prod * sum(liq[i] / max(l_tot, 1e-9) * P.MW[c] for i, c in enumerate(C)) * 3.6,
            "liq_in_th": l_tot * 3600 * 17.0 / 1000, "purge_kgh": purge * 3600 * sum(y[i] * P.MW[c] for i, c in enumerate(C)),
            "speed": u.speed, "power_recycle_kw": 2718.0 * (u.speed / SPEED_NOM) ** 3,
            "power_feed_kw": 19_800.0 * (feed_tot * 3600 / P.FEED_KMOLH) * math.log(p_sep / 23.1) / math.log(P.P_SEP / 23.1),
            "theta": self.theta,
            # component flows for balance checks, kmol/h
            "feed_n": [x * 3600 for x in feed], "liq_n": [x * 3600 for x in liq],
            "purge_n": [purge * yi * 3600 for yi in y],
        }
        return self.out

    def _t_sep_prev(self):
        return getattr(self, "_t_sep", P.T_SEP)
