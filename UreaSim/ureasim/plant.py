"""Plant = process model + controllers + valves + instruments + disturbances, stepped once per DCS scan."""
import numpy as np

from plantsim.control import AUTO, PI, Valve
from plantsim.disturbances import OU
from plantsim.instruments import InstrumentBank

from . import params as P
from .process import P_EVAP0, Inputs, Process
from .tags import NAMES, TAGS

_D = Process()
_D.step(Inputs())
_O = _D.out   # design operating point, for setpoints

# Controller tuning: kc in % per engineering unit, ti in s. Every valve gives its design flow at 50 %.
CONTROLLERS = {
    "PIC-100": dict(kc=40.0, ti=60.0, direct=True, sp=round(P.P_CO2_HDR - 1.013, 3), op=50.0),
    "AIC-201": dict(kc=25.0, ti=4000.0, direct=False, sp=P.NC_RATIO, op=50.0),
    "FIC-102": dict(kc=0.3, ti=15.0, direct=False, sp=round(_O["nh3_th"], 1), op=50.0),
    "PIC-201": dict(kc=2.0, ti=120.0, direct=True, sp=round(P.P_REACTOR - 1.013, 1), op=50.0),
    "FIC-301": dict(kc=0.3, ti=15.0, direct=False, sp=round(_O["steam_strip_th"], 1), op=50.0),
    "LIC-301": dict(kc=2.0, ti=600.0, direct=True, sp=50.0, op=50.0),
    "LIC-501": dict(kc=2.0, ti=900.0, direct=True, sp=50.0, op=50.0),
    "FIC-502": dict(kc=1.0, ti=15.0, direct=False, sp=round(_O["water_th"], 1), op=50.0),
    "LIC-601": dict(kc=2.0, ti=900.0, direct=True, sp=50.0, op=50.0),
    "TIC-701": dict(kc=2.0, ti=300.0, direct=False, sp=P.T_EVAP, op=50.0),
    "PIC-701": dict(kc=1.0, ti=60.0, direct=True, sp=round(1000 * P_EVAP0, 1), op=50.0),
}
# AIC-201's output is an NH3/CO2 ratio trim: FIC-102.SP = NH3_TH0 x (FI-101 / CO2_TH0) x AIC-201.OP / 50 (ADR 0012)
CO2_TH0, NH3_TH0 = _O["co2_th"], _O["nh3_th"]
VALVES = {"PIC-100": "FV-101", "FIC-102": "FV-102", "PIC-201": "PV-401", "FIC-301": "FV-301", "LIC-301": "LV-301",
          "LIC-501": "LV-501", "FIC-502": "FV-502", "LIC-601": "LV-601", "TIC-701": "TV-701", "PIC-701": "PV-701"}


class Plant:
    def __init__(self, seed=0, start_hour_local=0.0, dt=P.DT, streams=None):
        """streams: the upstream AmmoniaSim run's true streams, one row per minute (plantsim.streams.read). Without
        them the feeds are constant at design."""
        self.dt = dt
        self.up = None if streams is None else (streams["makeup_h2_kmol_h"].to_numpy(),
                                                streams["nh3_product_t_h"].to_numpy())
        self.rng = np.random.default_rng(seed)
        self.proc = Process()
        self.ctl = {k: PI(k, **v) for k, v in CONTROLLERS.items()}
        self.valves = {k: Valve(CONTROLLERS[k]["op"]) for k in VALVES}
        self.inst = InstrumentBank(TAGS, self.rng, dt)
        self.t = 0.0
        self.start_hour = start_hour_local
        d = lambda s, tau: OU(self.rng, s, tau, dt)
        self.dist = dict(co2=d(0.004, 900), steam=d(0.005, 6 * 3600), vac=d(0.03, 6 * 3600))
        self._idx = {n: i for i, n in enumerate(NAMES)}
        self.mod = dict(strip=0.0, cond=0.0, co2_cap=0.0, evap_res=0.0, bias={})
        self.proc.step(self._inputs(), dt)   # first evaluation so outputs exist

    def feed(self, row):
        """Live coupling: the upstream ammonia plant's true streams for the current minute (its Plant.streams()),
        given before the step. Replaces the streams a batch run passes to the constructor."""
        self.up = (np.array([row["makeup_h2_kmol_h"]]), np.array([row["nh3_product_t_h"]]))

    def resume_from(self, values):
        """Live upgrade (PlantSimCore ADR 0011): carry the NH3 inventory over from the old run (the other states are
        controlled and settle in minutes). A ship loading at the seam starts its parcel again."""
        if "LI-100" in values:
            self.proc.nh3_store = values["LI-100"] / 100 * P.NH3_STORE_CAP_T
        if values.get("FI-105", 0) > 1:
            self.proc.ship_loaded = 0.0

    def apply_faults(self, faults):
        """faults: [(fault type, current magnitude)] from the scenario, applied to this step."""
        m = dict(strip=0.0, cond=0.0, co2_cap=0.0, evap_res=0.0, bias={})
        for kind, x in faults:
            if kind == "stripper_efficiency_loss":
                m["strip"] += x
            elif kind == "condenser_fouling":
                m["cond"] += x
            elif kind == "co2_compressor_capacity":
                m["co2_cap"] += x
            elif kind == "biuret_excursion":
                m["evap_res"] += x
            elif kind == "nh3_flowmeter_bias":
                m["bias"]["FIC-102.PV"] = x
        self.mod = m

    def _inputs(self):
        pos = {k: v.pos for k, v in self.valves.items()}
        feeds = {}
        if self.up is not None:
            i = min(int(self.t // 60), len(self.up[0]) - 1)
            feeds = dict(co2_avail=P.CO2_PER_H2 * self.up[0][i] / 3600, nh3_in_th=self.up[1][i])
        m = self.mod
        return Inputs(**feeds, co2_pos=pos["PIC-100"], nh3_pos=pos["FIC-102"], drum_pos=pos["PIC-201"],
                      strip_steam_pos=pos["FIC-301"], strip_lv_pos=pos["LIC-301"], carb_pump_pos=pos["LIC-501"],
                      water_pos=pos["FIC-502"], urea_lv_pos=pos["LIC-601"], evap_steam_pos=pos["TIC-701"],
                      vac_pos=pos["PIC-701"], co2_factor=1 + self.dist["co2"](),
                      steam_factor=1 + self.dist["steam"](), vac_factor=1 + self.dist["vac"](),
                      strip_factor=1 - m["strip"], cond_ua_factor=1 - m["cond"], co2_cap_factor=1 - m["co2_cap"],
                      evap_res_factor=1 + m["evap_res"])

    def _true_values(self):
        o = self.proc.out
        lv = o["level"]
        v = {
            "FI-100": o["co2_avail_th"], "PIC-100.PV": o["p_co2"] - 1.013, "FI-101": o["co2_th"],
            "FI-103": o["co2_vent_th"], "FI-104": o["nh3_in_th"], "LI-100": o["nh3_store_pct"], "FI-105": o["nh3_export_th"], "FIC-102.PV": o["nh3_th"],
            "AIC-201.PV": o["nc"], "PIC-201.PV": o["p_syn"] - 1.013,
            "TI-200": o["t_cond"], "TI-201": o["t_rx"][0], "TI-202": o["t_rx"][1], "TI-203": o["t_rx"][2],
            "PI-401": o["p_drum"] - 1.013, "TI-401": o["t_drum"], "FI-401": o["steam_lp_th"],
            "FIC-301.PV": o["steam_strip_th"], "LIC-301.PV": lv["stripper"], "FI-301": o["sl_th"],
            "LIC-501.PV": lv["carbamate_tank"], "FI-501": o["carb_th"], "FIC-502.PV": o["water_th"],
            "LIC-601.PV": lv["urea_tank"], "FI-601": o["evap_feed_th"], "TIC-701.PV": o["t_evap"],
            "PIC-701.PV": o["p_evap_mbar"], "FI-701": o["steam_evap_th"], "FI-702": o["melt_th"],
            "AI-701": o["melt_wt"], "AI-702": o["biuret_wt"],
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
            if k == "FIC-102":                                       # remote setpoint: NH3 ratioed to CO2
                c.sp = NH3_TH0 * meas[self._idx["FI-101"]] / CO2_TH0 * self.ctl["AIC-201"].op / 50
            c.update(meas[self._idx[f"{k}.PV"]], self.dt)
            if k in self.valves:
                self.valves[k].update(c.op, self.dt)
        self.proc.step(self._inputs(), self.dt)
        self.t += self.dt
        for k, c in self.ctl.items():
            meas[self._idx[f"{k}.OP"]], meas[self._idx[f"{k}.SP"]], meas[self._idx[f"{k}.MODE"]] = c.op, c.sp, c.mode
        return meas

    def set(self, tag, value):
        """Operator entry: 'PIC-201.SP', 'LIC-301.MODE', 'LIC-301.OP' (MAN only). FIC-102.SP is remote (set by
        AIC-201 every scan)."""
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
