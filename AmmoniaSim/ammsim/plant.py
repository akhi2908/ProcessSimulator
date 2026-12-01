"""Plant = process model + controllers + valves + instruments + disturbances, stepped once per DCS scan."""
import math

import numpy as np

from plantsim.control import AUTO, PI, Valve
from plantsim.disturbances import OU
from plantsim.instruments import InstrumentBank

from . import params as P
from .loop import FEED_MAX, POS_NOM, PURGE_MAX, SPEED_NOM, Inputs, Loop
from .tags import BY_NAME, NAMES, TAGS

# Controller tuning: kc in % per engineering unit, ti in s
CONTROLLERS = {
    "FIC-101": dict(kc=0.3, ti=15.0, direct=False, sp=71.0, op=POS_NOM["feed"]),
    "TIC-301": dict(kc=0.8, ti=60.0, direct=True, sp=306.0, op=POS_NOM["quench"]),
    "TIC-302": dict(kc=0.8, ti=60.0, direct=True, sp=420.0, op=POS_NOM["quench"]),
    "TIC-303": dict(kc=0.8, ti=60.0, direct=True, sp=424.0, op=POS_NOM["quench"]),
    "LIC-501": dict(kc=2.0, ti=900.0, direct=True, sp=50.0, op=POS_NOM["product"]),
    "FIC-503": dict(kc=0.5, ti=20.0, direct=False, sp=43.0, op=POS_NOM["purge"]),
    "AIC-502": dict(kc=15.0, ti=3600.0, direct=False, sp=3.40, op=50.0),   # trims front-end air
}
HN_TRIM = 0.15   # makeup H2/N2 change for AIC-502 output 0 -> 50 %
VALVES = {"TIC-301": "TV-301", "TIC-302": "TV-302", "TIC-303": "TV-303", "LIC-501": "LV-501",
          "FIC-101": "FV-101", "FIC-503": "FV-503", "AIC-502": "HN-TRIM"}
SPEED_RATE = 20.0  # rpm/s, recycle compressor speed ramp limit


class Plant:
    def __init__(self, seed=0, start_hour_local=0.0, dt=P.DT):
        self.dt = dt
        self.rng = np.random.default_rng(seed)
        self.loop = Loop()
        self.ctl = {k: PI(k, **v) for k, v in CONTROLLERS.items()}
        self.valves = {k: Valve(v["op"]) for k, v in CONTROLLERS.items()}
        self.speed_sp = SPEED_NOM
        self.speed = SPEED_NOM
        self.inst = InstrumentBank(TAGS, self.rng, dt)
        self.t = 0.0
        self.start_hour = start_hour_local
        d = lambda s, tau: OU(self.rng, s, tau, dt)
        self.dist = dict(cw=d(0.8, 2 * 86400), hn=d(0.01, 6 * 3600), inert=d(0.0003, 86400),
                         feed=d(0.004, 900), oxy=d(0.3, 7200))
        # fault modifiers (set by the scenario each step)
        self.mod = dict(oxygenates_add=0.0, cooler_ua_loss=0.0, hn_delta=0.0, stiction={}, bias={})
        self._idx = {n: i for i, n in enumerate(NAMES)}
        self.loop.step(self._inputs(), dt)   # first evaluation so outputs exist

    def apply_faults(self, faults):
        """faults: [(fault type, current magnitude)] from the scenario, applied to this step."""
        m = dict(oxygenates_add=0.0, cooler_ua_loss=0.0, hn_delta=0.0, stiction={}, bias={})
        for kind, x in faults:
            if kind == "oxygenate_slip":
                m["oxygenates_add"] += x
            elif kind == "cooler_fouling":
                m["cooler_ua_loss"] += x
            elif kind == "makeup_hn_upset":
                m["hn_delta"] += x
            elif kind == "valve_stiction" and x > 0:
                m["stiction"]["TV-302"] = x
            elif kind == "level_transmitter_bias":
                m["bias"]["LIC-501.PV"] = x
        self.mod = m

    def streams(self):
        """True values a downstream unit (urea) needs, exported once per minute to key/site_streams.parquet:
        makeup gas (proxy for front-end rate, hence CO2 production) and liquid NH3 product."""
        o = self.loop.out
        return {"makeup_t_h": o["feed_th"], "makeup_h2_kmol_h": o["feed_n"][0], "makeup_n2_kmol_h": o["feed_n"][1],
                "nh3_product_t_h": o["product_th"]}

    # ---------- disturbances and inputs ----------
    def _inputs(self):
        hour = (self.start_hour + self.t / 3600.0) % 24
        t_cw = P.T_CW_NOMINAL + 1.5 * math.sin(2 * math.pi * (hour - 9) / 24) + self.dist["cw"]()
        trim = (self.valves["AIC-502"].pos - 50.0) / 50.0 * HN_TRIM
        hn = P.FEED_Y["H2"] / P.FEED_Y["N2"] + trim + self.dist["hn"]() + self.mod["hn_delta"]
        inert = P.FEED_Y["CH4"] + P.FEED_Y["Ar"] + self.dist["inert"]()
        h2n2 = 1.0 - inert
        feed_y = {"H2": h2n2 * hn / (1 + hn), "N2": h2n2 / (1 + hn), "NH3": 0.0,
                  "CH4": inert * 0.524, "Ar": inert * 0.476}
        pos = {k: v.pos for k, v in self.valves.items()}
        return Inputs(quench_pos=(pos["TIC-301"], pos["TIC-302"], pos["TIC-303"]),
                      feed_pos=pos["FIC-101"] * (1 + self.dist["feed"]()), purge_pos=pos["FIC-503"],
                      product_pos=pos["LIC-501"], speed=self.speed, t_cw=t_cw, feed_y=feed_y,
                      oxygenates_ppm=max(0.0, 2.0 + self.dist["oxy"]() + self.mod["oxygenates_add"]),
                      cooler_ua_factor=1.0 - self.mod["cooler_ua_loss"])

    # ---------- one scan ----------
    def _true_values(self):
        o = self.loop.out
        y = o["y_loop"]
        v = {
            "FIC-101.PV": o["feed_th"], "AI-101": o["feed_hn"], "AI-102": o["feed_inerts_pct"],
            "AI-103": o["feed_oxygenates_ppm"], "JI-101": o["power_feed_kw"],
            "SIC-201.PV": self.speed, "FI-201": o["w_rec_th"], "PI-201": o["p_conv"] - 1.013,
            "JI-201": o["power_recycle_kw"], "TI-300": o["t_conv_feed"], "TI-301": o["t_preheat_out"],
            "TIC-301.PV": o["t_bed_in"][0], "TIC-302.PV": o["t_bed_in"][1], "TIC-303.PV": o["t_bed_in"][2],
            "TI-311": o["t_bed_mid"][0], "TI-312": o["t_bed_out"][0], "TI-321": o["t_bed_mid"][1],
            "TI-322": o["t_bed_out"][1], "TI-331": o["t_bed_mid"][2], "TI-332": o["t_bed_out"][2],
            "AI-301": 100 * o["y_conv_out_nh3"], "TI-401": o["t_preheat_hot_out"], "TI-402": o["t_steamgen_out"],
            "FI-401": o["steam_th"], "TI-403": o["t_ic_hot_out"], "TI-404": o["t_cool_out"],
            "TI-405": o["t_cw"], "TI-406": o["t_cw_ret"], "PI-501": o["p_sep"] - 1.013, "TI-501": o["t_sep"],
            "LIC-501.PV": o["level_pct"], "FI-502": o["product_th"], "FIC-503.PV": o["purge_kgh"],
            "AI-501": 100 * (y[3] + y[4]), "AIC-502.PV": y[0] / y[1], "AI-503": 100 * y[2],
            "SIC-201.SP": self.speed_sp,
        }
        for k, c in self.ctl.items():
            v[f"{k}.SP"], v[f"{k}.OP"], v[f"{k}.MODE"] = c.sp, c.op, c.mode
        for k, name in VALVES.items():
            if f"{name}.POS" in self._idx:
                v[f"{name}.POS"] = self.valves[k].pos
        return np.array([v[n] for n in NAMES], dtype=float)

    def step(self):
        """Measure, control, actuate, advance the process. Returns the measured tag vector."""
        self.inst.bias[:] = 0.0
        for tag, b in self.mod["bias"].items():
            self.inst.bias[self._idx[tag]] = b
        meas = self.inst.measure(self._true_values())
        for k, c in self.ctl.items():
            c.update(meas[self._idx[f"{k}.PV"]], self.dt)
            self.valves[k].stiction = self.mod["stiction"].get(VALVES[k], 0.0)
            self.valves[k].update(c.op, self.dt)
        self.speed += max(-SPEED_RATE * self.dt, min(SPEED_RATE * self.dt, self.speed_sp - self.speed))
        self.loop.step(self._inputs(), self.dt)
        self.t += self.dt
        # status tags reflect the controller state after this scan's update
        for k, c in self.ctl.items():
            meas[self._idx[f"{k}.OP"]], meas[self._idx[f"{k}.SP"]], meas[self._idx[f"{k}.MODE"]] = c.op, c.sp, c.mode
        meas[self._idx["SIC-201.SP"]] = self.speed_sp
        return meas

    def set(self, tag, value):
        """Operator entry: 'TIC-302.SP', 'LIC-501.MODE', 'LIC-501.OP' (MAN only), 'SIC-201.SP'."""
        if tag == "SIC-201.SP":
            self.speed_sp = float(value)
            return
        loop, attr = tag.split(".")
        c = self.ctl[loop]
        if attr == "SP":
            c.sp = float(value)
        elif attr == "MODE":
            c.mode = int(value)
        elif attr == "OP" and c.mode != AUTO:
            c.op = float(value)
        else:
            raise ValueError(f"cannot set {tag}")
