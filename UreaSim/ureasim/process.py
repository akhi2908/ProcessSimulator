"""Urea plant process model, dynamic, stepped once per DCS scan.

HP: carbamate condenser with an HP gas space -> reactor (3 CSTRs, as reactor.py) -> HP stripper (fresh CO2 strips,
decomposition follows the steam duty) -> stripper bottom. The condenser condenses UA (T_cond - T_drum) worth of
carbamate; T_cond rises with synthesis pressure and T_drum is the saturation temperature of its steam drum, so the
drum pressure sets the synthesis pressure. Uncondensed CO2 fills the HP gas space (ideal gas: pressure follows its
inventory) and condenses in the reactor.
Feeds: CO2 arrives in the compressor suction header (from AmmoniaSim's makeup H2, ADR 0007); the compressor flow
scales with suction pressure and its capacity valve; above P_CO2_VENT the header vents. NH3 is drawn from storage.
LP ([SA02] 4 bar): all remaining carbamate decomposes; the gas is condensed with process water into the carbamate
tank, pumped back through the HP scrubber to the condenser. Urea solution tank -> one-stage vacuum evaporator; melt
water follows Raoult's law (ideal urea-water, [ASM]).
Flows in kmol/s by component (P.COMP order), masses kg, heat W. Design values come from loop.solve() at design.
"""
import math
from dataclasses import dataclass

import numpy as np

from . import loop as L
from . import params as P
from . import reactor as RX
from . import thermo as T

NH3, CO2, H2O, CARB, UREA = range(5)
MW = np.array([P.MW[c] for c in P.COMP])
Q1 = -P.DH_CARB * 1e3          # J per kmol carbamate formed
Q2 = P.DH_DEHYD * 1e3          # J per kmol urea formed
DEHYD = np.array([0.0, 0.0, 1.0, -1.0, 1.0])


def vec(d):
    return np.array([d[c] for c in P.COMP], dtype=float)


def mass(n):
    return float(n @ MW)


def psat_water(t_c):
    """bar, [NIST] Antoine for water, 379-573 K."""
    return 10 ** (3.55959 - 643.748 / (t_c + 273.15 - 198.043))


def tsat_water(p_bar):
    return 643.748 / (3.55959 - math.log10(p_bar)) + 198.043 - 273.15


def x_water_melt(wt_pct):
    w, u = (100 - wt_pct) / P.MW["H2O"], wt_pct / P.MW["UREA"]
    return w / (w + u)


def biuret_wt(t_c, tau, tau0):
    """wt% biuret in the melt: proportional to evaporator residence (low conversion), Arrhenius in temperature."""
    return P.BIURET_WT * tau / tau0 * math.exp(-P.EA_BIURET / 8.314 * (1 / (t_c + 273.15) - 1 / (P.T_EVAP + 273.15)))


def form_carbamate(n):
    xi = min(n[CO2], n[NH3] / 2)
    m = n.copy()
    m[NH3] -= 2 * xi
    m[CO2] -= xi
    m[CARB] += xi
    return m, xi


# ---------- design point [CAL] ----------
D = L.solve()
FRESH_CO2, FRESH_NH3 = D["fresh_co2"], D["fresh_nh3"]                  # kmol/s
STEAM_STRIP = D["q_stripper_w"] / P.H_FG_HP                            # kg/s
GAS_TO_RX = D["reactor_feed"]["CO2"]                                   # kmol/s uncondensed CO2 into the reactor
COND0 = D["stripper_gas"]["CO2"] - GAS_TO_RX                           # kmol/s carbamate formed in the condenser
T_DRUM0 = tsat_water(P.P_DRUM)
UA_COND = COND0 * Q1 / (P.T_IN - T_DRUM0)                              # W/K
N_GAS0 = GAS_TO_RX * P.TAU_GAS                                         # kmol CO2 in the HP gas space
M_COND0 = mass(vec(D["stripper_gas"]) + vec(D["lp_return"])) + FRESH_NH3 * P.MW["NH3"]   # kg/s through the condenser
STEAM_LP0 = COND0 * Q1 / P.H_FG_LP                                     # kg/s raised in the condenser
DRUM_CAP = P.DRUM_TAU * STEAM_LP0 / (P.P_DRUM - P.P_STEAM_HDR)         # kg/bar
SL0 = vec(D["stripper_liquid"])
M_SL0 = mass(SL0)                                                      # kg/s stripper bottoms
WATER0 = D["lp_return"]["H2O"]                                         # kmol/s process water to LP
CT0 = vec(D["lp_return"])
M_CT0 = mass(CT0)                                                      # kg/s carbamate recycle
UT0 = np.array([0.0, 0.0, SL0[H2O], 0.0, SL0[UREA]])
M_UT0 = mass(UT0)                                                      # kg/s urea solution
XW_MELT0 = x_water_melt(P.MELT_WT)
P_EVAP0 = XW_MELT0 * psat_water(P.T_EVAP)                              # bar a
EVAP0 = UT0[H2O] - UT0[UREA] * XW_MELT0 / (1 - XW_MELT0)              # kmol/s water evaporated
Q_EVAP0 = M_UT0 * P.CP_SOL * (P.T_EVAP - P.T_EVAP_FEED) + EVAP0 * P.MW["H2O"] * P.H_FG_EV
VAC_CAP = P.VAC_TAU * EVAP0 * P.MW["H2O"] / P_EVAP0                   # kg/bar
CO2_HDR_CAP = P.TAU_CO2_HDR * FRESH_CO2 / P.P_CO2_HDR                  # kmol/bar
NH3_DESIGN_TH = FRESH_NH3 * P.MW["NH3"] * 3.6                          # t/h
HOLD_MAX = {"stripper": 2 * M_SL0 * P.HOLD_S["stripper"], "carbamate_tank": 2 * M_CT0 * P.HOLD_S["carbamate_tank"],
            "urea_tank": 2 * M_UT0 * P.HOLD_S["urea_tank"]}           # kg at 100 % level


@dataclass
class Inputs:
    """Valve positions (%; 50 % gives the design flow, 100 % twice it) and disturbance factors."""
    co2_pos: float = 50.0          # FV-101 fresh CO2
    nh3_pos: float = 50.0          # FV-102 fresh NH3
    drum_pos: float = 50.0         # PV-401 condenser steam export
    strip_steam_pos: float = 50.0  # FV-301 stripper HP steam
    strip_lv_pos: float = 50.0     # LV-301 stripper bottoms to LP
    carb_pump_pos: float = 50.0    # LV-501 carbamate recycle pump
    water_pos: float = 50.0        # FV-502 process water to the LP condenser
    urea_lv_pos: float = 50.0      # LV-601 evaporator feed
    evap_steam_pos: float = 50.0   # TV-701 evaporator steam
    vac_pos: float = 50.0          # PV-701 vacuum system
    co2_factor: float = 1.0        # compressor capacity
    co2_avail: float = FRESH_CO2   # kmol/s CO2 arriving from the ammonia plant
    nh3_in_th: float = NH3_DESIGN_TH  # t/h NH3 product into storage
    steam_factor: float = 1.0
    vac_factor: float = 1.0
    # faults (milestone 6): 1.0 is healthy
    strip_factor: float = 1.0      # HP stripper decomposition per unit steam
    cond_ua_factor: float = 1.0    # HP carbamate condenser UA
    co2_cap_factor: float = 1.0    # CO2 compressor maximum capacity
    evap_res_factor: float = 1.0   # evaporator melt residence


class Process:
    def __init__(self):
        n, t = D["reactor_feed"], P.T_IN
        self.st_n, self.st_t, self.st_m = [], [], []
        for _ in range(P.N_STAGES):
            n, t = RX.stage(n, t, RX.K2_REF)
            v = vec(n)
            hold = v / v.sum() * RX.HOLDUP_STAGE
            self.st_n.append(hold)
            self.st_t.append(t)
            self.st_m.append(mass(hold))
        self.rx_out = vec(D["reactor_out"])
        self.n_gas = N_GAS0
        self.p_syn = P.P_REACTOR
        self.p_drum = P.P_DRUM
        self.hold = {k: v / 2 for k, v in HOLD_MAX.items()}            # kg
        self.ct_n = CT0 / M_CT0 * self.hold["carbamate_tank"]          # kmol
        self.ut_n = UT0 / M_UT0 * self.hold["urea_tank"]
        self.t_evap, self.p_evap = P.T_EVAP, P_EVAP0
        self.p_co2, self.nh3_store = P.P_CO2_HDR, P.NH3_STORE_T0
        self.ship_loaded = None                                        # t loaded into the ship at the jetty, or None
        self.out = {}

    def step(self, u: Inputs, dt=P.DT):
        o = {}
        # feeds and recycle
        cap = min(u.co2_pos / 50, P.CO2_COMP_MAX * u.co2_cap_factor)
        co2 = FRESH_CO2 * cap * u.co2_factor * self.p_co2 / P.P_CO2_HDR
        vent = FRESH_CO2 * max(self.p_co2 - P.P_CO2_VENT, 0.0)          # full design flow at 1 bar over
        self.p_co2 = max(self.p_co2 + dt * (u.co2_avail - co2 - vent) / CO2_HDR_CAP, 0.05)
        nh3 = FRESH_NH3 * u.nh3_pos / 50 if self.nh3_store > 0 else 0.0
        cap_t = P.NH3_STORE_CAP_T                                      # surplus NH3 leaves by ship (ADR 0014)
        if self.ship_loaded is None and self.nh3_store >= P.NH3_SHIP_START * cap_t:
            self.ship_loaded = 0.0
        ship = P.NH3_SHIP_RATE_TH if self.ship_loaded is not None else 0.0
        if self.ship_loaded is not None:
            self.ship_loaded += ship * dt / 3600
            if self.ship_loaded >= P.NH3_SHIP_PARCEL_T or self.nh3_store <= P.NH3_SHIP_MIN * cap_t:
                self.ship_loaded = None
        self.nh3_store += dt / 3600 * (u.nh3_in_th - nh3 * P.MW["NH3"] * 3.6 - ship)
        m_ct = min(M_CT0 * u.carb_pump_pos / 50, self.hold["carbamate_tank"] / dt)
        ct_out = self.ct_n / mass(self.ct_n) * m_ct
        water = WATER0 * u.water_pos / 50

        # HP stripper
        rx = self.rx_out
        q_strip = STEAM_STRIP * u.strip_steam_pos / 50 * P.H_FG_HP * u.steam_factor
        dec = min(P.STRIP_DECOMP_SHARE * q_strip / Q1 * u.strip_factor, P.STRIP_MAX * rx[CARB])
        gas = np.zeros(5)
        gas[NH3], gas[CO2] = rx[NH3] + 2 * dec, rx[CO2] + dec + co2
        liq = rx.copy()
        liq[NH3] = liq[CO2] = 0.0
        liq[CARB] -= dec

        # carbamate condenser and HP gas space. The gas space settles in seconds (shorter than a scan), so its
        # balance gas_in = cond(p) + n_gas(p) / tau is solved for p each scan (linear in p). The gas leaves with the
        # condensate, so its residence tau = TAU_GAS at design throughput and scales inversely with throughput.
        t_drum = tsat_water(self.p_drum)
        a = UA_COND * u.cond_ua_factor / Q1                # kmol/s condensed per K
        thru = (mass(gas + ct_out) + nh3 * P.MW["NH3"]) / M_COND0
        b = N_GAS0 / P.P_REACTOR / P.TAU_GAS * thru        # kmol/s to the reactor per bar
        c0 = a * (P.T_IN - P.DT_DP_COND * P.P_REACTOR - t_drum)
        self.p_syn = max((gas[CO2] - c0) / (a * P.DT_DP_COND + b), 0.0)
        cond = a * (P.T_IN + P.DT_DP_COND * (self.p_syn - P.P_REACTOR) - t_drum)
        if cond < 0:                                       # drum hotter than the condensing gas: nothing condenses
            cond, self.p_syn = 0.0, gas[CO2] / b
        t_cond = P.T_IN + P.DT_DP_COND * (self.p_syn - P.P_REACTOR)
        self.n_gas = N_GAS0 * self.p_syn / P.P_REACTOR
        gas_to_rx = gas[CO2] - cond
        feed = gas + ct_out
        feed[NH3] += nh3 - 2 * cond
        feed[CO2] = gas_to_rx
        feed[CARB] += cond
        steam_lp = cond * Q1 / P.H_FG_LP
        export = max(STEAM_LP0 * u.drum_pos / 50 * (self.p_drum - P.P_STEAM_HDR) / (P.P_DRUM - P.P_STEAM_HDR), 0.0)
        self.p_drum += dt * (steam_lp - export) / DRUM_CAP

        # reactor stages
        n_in, t_in = feed, t_cond
        for i in range(P.N_STAGES):
            n_in, xi1 = form_carbamate(n_in)
            m_in = mass(n_in)
            st, tt, m = self.st_n[i], self.st_t[i], self.st_m[i]
            out = st * (m_in / m)
            tot = st.sum()
            r = RX.k_rate(tt, RX.K2_REF) * tot * (st[CARB] - st[UREA] * st[H2O] / tot / T.k_eq(tt)) / tot
            self.st_n[i] = st + dt * (n_in - out + r * DEHYD)
            self.st_t[i] = tt + dt * (m_in * P.CP_LIQ * (t_in - tt) + Q1 * xi1 - Q2 * r) / (m * P.CP_LIQ)
            n_in, t_in = out, tt
        self.rx_out = n_in

        # stripper bottom level -> LP decomposer
        m_liq = mass(liq)
        m_sl = min(M_SL0 * u.strip_lv_pos / 50, self.hold["stripper"] / dt + m_liq)
        self.hold["stripper"] += dt * (m_liq - m_sl)
        sl = liq * (m_sl / m_liq)
        ct_in = np.array([sl[NH3], 0.0, water, sl[CARB], 0.0])      # LP gas recondensed as carbamate solution
        ut_in = np.array([0.0, 0.0, sl[H2O], 0.0, sl[UREA]])
        self.ct_n += dt * (ct_in - ct_out)
        self.hold["carbamate_tank"] = mass(self.ct_n)
        m_ut = min(M_UT0 * u.urea_lv_pos / 50, self.hold["urea_tank"] / dt)
        ut_out = self.ut_n / mass(self.ut_n) * m_ut
        self.ut_n += dt * (ut_in - ut_out)
        self.hold["urea_tank"] = mass(self.ut_n)

        # vacuum evaporator
        x_w = min(self.p_evap / psat_water(self.t_evap), ut_out[H2O] / max(ut_out.sum(), 1e-12))
        melt_w = ut_out[UREA] * x_w / (1 - x_w)
        evap = max(ut_out[H2O] - melt_w, 0.0)
        q_evap = Q_EVAP0 * u.evap_steam_pos / 50
        self.t_evap += dt * (q_evap - m_ut * P.CP_SOL * (self.t_evap - P.T_EVAP_FEED)
                             - evap * P.MW["H2O"] * P.H_FG_EV) / (P.EVAP_HOLD_KG * P.CP_SOL)
        tau_melt = P.EVAP_HOLD_KG * u.evap_res_factor / max(m_ut, 0.01 * M_UT0)
        vac = EVAP0 * P.MW["H2O"] * u.vac_pos / 50 * self.p_evap / P_EVAP0 * u.vac_factor
        self.p_evap = max(self.p_evap + dt * (evap * P.MW["H2O"] - vac) / VAC_CAP, 1e-4)

        rx = self.rx_out
        o.update(
            co2_th=co2 * P.MW["CO2"] * 3.6, nh3_th=nh3 * P.MW["NH3"] * 3.6, p_co2=self.p_co2,
            co2_avail_th=u.co2_avail * P.MW["CO2"] * 3.6, co2_vent_th=vent * P.MW["CO2"] * 3.6,
            nh3_in_th=u.nh3_in_th, nh3_store_pct=100 * self.nh3_store / P.NH3_STORE_CAP_T, nh3_export_th=ship,
            nc=(rx[NH3] + 2 * rx[CARB] + 2 * rx[UREA]) / (rx[CO2] + rx[CARB] + rx[UREA]),
            conversion=rx[UREA] / (rx[CO2] + rx[CARB] + rx[UREA]),
            p_syn=self.p_syn, t_cond=t_cond, t_rx=list(self.st_t), p_drum=self.p_drum, t_drum=t_drum,
            steam_lp_th=export * 3.6, steam_strip_th=q_strip / P.H_FG_HP * 3.6, strip_dec=dec / max(rx[CARB], 1e-12),
            sl_th=m_sl * 3.6, carb_th=m_ct * 3.6, water_th=water * P.MW["H2O"] * 3.6, evap_feed_th=m_ut * 3.6,
            t_evap=self.t_evap, p_evap_mbar=1000 * self.p_evap, steam_evap_th=q_evap / P.H_FG_EV * 3.6,
            melt_th=(ut_out[UREA] * P.MW["UREA"] + melt_w * P.MW["H2O"]) * 3.6,
            biuret_wt=biuret_wt(self.t_evap, tau_melt, P.EVAP_HOLD_KG / M_UT0),
            urea_td=ut_out[UREA] * P.MW["UREA"] * 86.4,
            melt_wt=100 * ut_out[UREA] * P.MW["UREA"] / max(ut_out[UREA] * P.MW["UREA"] + melt_w * P.MW["H2O"], 1e-12),
            level={k: 100 * v / HOLD_MAX[k] for k, v in self.hold.items()})
        self.out = o
        return o
