"""A one-tank unit used only to test the core: level PI on the outlet valve, noisy inflow, an analyser and a
lab result. Small enough that a scenario of a few hours runs in well under a second."""
from pathlib import Path

import numpy as np

from plantsim.control import AUTO, PI, Valve
from plantsim.describe import build
from plantsim.disturbances import OU
from plantsim.instruments import InstrumentBank
from plantsim.tags import Tag, loop_tags
from plantsim.unit import Unit

DT = 10.0
TAGS = [
    *loop_tags("LIC-1", "Tank level", "%", 0, 100, "level", "NODE-A", "Outlet valve LV-1 demand"),
    Tag("LV-1.POS", "Outlet valve position", "%", 0, 100, "valve", "IND", node="NODE-A"),
    Tag("FI-1", "Tank inflow", "t/h", 0, 100, "flow", "IND", node="NODE-A"),
    Tag("FI-2", "Tank outflow", "t/h", 0, 100, "flow", "IND", node="NODE-B"),
    Tag("TI-1", "Tank temperature", "degC", 0, 100, "temperature", "IND", node="NODE-B"),
    Tag("AI-1", "Tank concentration", "mol%", 0, 10, "analyzer", "IND", node="NODE-B", delay_s=120),
    Tag("QI-1", "Tank concentration, lab", "mol%", 0, 10, "lab", "IND", node="NODE-B", delay_s=3600),
]
NAMES = [t.name for t in TAGS]
FAULTS = {
    "inflow_step": dict(default=10.0, units="t/h added to inflow", cause="Upstream flow increase",
                        evidence=["FI-1", "LIC-1.OP", "FI-2"],
                        live=dict(magnitude=(5, 15), ramp_hours=(0.5, 2), days=(1, 5))),
    "level_bias": dict(default=5.0, units="% bias on LIC-1.PV", cause="Level transmitter drifting high",
                       evidence=["LIC-1.PV", "LV-1.POS", "FI-2"],
                       live=dict(magnitude=(3, 8), ramp_hours=(1, 4), days=(1, 5))),
}
ACTIONS = (dict(tag="LIC-1.SP", delta=(2, 5), sign=0, hours=(2, 12), note="tank level setpoint changed"),
           dict(tag="LIC-1.MODE", hours=(0.1, 0.5), note="level controller to MAN"))
CONTROLLERS = {"LIC-1": dict(kc=2.0, ti=300.0, direct=True, sp=50.0, op=50.0)}
AREA = 0.5           # t per % level
CV = 1.0             # outflow t/h per % valve at 100 % level, sqrt law


class Plant:
    def __init__(self, seed=0, start_hour_local=0.0, streams=None):
        """streams: an upstream toy run's streams (the downstream toy unit, DOWN): its outflow is this tank's
        inflow."""
        self.up = None if streams is None else streams["outflow_t_h"].to_numpy()
        self.t = 0.0
        self.rng = np.random.default_rng(seed)
        self.ctl = {k: PI(k, **v) for k, v in CONTROLLERS.items()}
        self.valve = Valve(50.0)
        self.inst = InstrumentBank(TAGS, self.rng, DT)
        self.level, self.conc = 50.0, 5.0
        self.dist = dict(fin=OU(self.rng, 1.0, 600, DT), temp=OU(self.rng, 0.5, 3600, DT))
        self.inflow_add, self.bias = 0.0, 0.0
        self._idx = {n: i for i, n in enumerate(NAMES)}

    def apply_faults(self, faults):
        self.inflow_add = sum(x for k, x in faults if k == "inflow_step")
        self.bias = sum(x for k, x in faults if k == "level_bias")

    def _fin(self):
        base = 50.0 * np.sqrt(0.5) if self.up is None else self.up[min(int(self.t // 60), len(self.up) - 1)]
        return base + self.dist["fin"]() + self.inflow_add

    def feed(self, row):
        """Live coupling: the upstream toy plant's streams() for the current minute."""
        self.up = np.array([row["outflow_t_h"]])

    def step(self):
        fin = self._fin()
        fout = CV * self.valve.pos * np.sqrt(max(self.level, 0.0) / 100)
        c = self.ctl["LIC-1"]
        true = {"LIC-1.PV": self.level, "LIC-1.SP": c.sp, "LIC-1.OP": c.op, "LIC-1.MODE": c.mode,
                "LV-1.POS": self.valve.pos, "FI-1": fin, "FI-2": fout, "TI-1": 40 + self.dist["temp"](),
                "AI-1": self.conc, "QI-1": self.conc}
        self.inst.bias[:] = 0.0
        self.inst.bias[self._idx["LIC-1.PV"]] = self.bias
        meas = self.inst.measure(np.array([true[n] for n in NAMES], dtype=float))
        c.update(meas[self._idx["LIC-1.PV"]], DT)
        self.valve.update(c.op, DT)
        self.level = min(100.0, max(0.0, self.level + DT / 3600 * (fin - fout) / AREA))
        self.conc += DT / 3600 * (5.0 + 0.05 * (fin - 35) - self.conc)
        meas[self._idx["LIC-1.SP"]], meas[self._idx["LIC-1.OP"]], meas[self._idx["LIC-1.MODE"]] = c.sp, c.op, c.mode
        self.t += DT
        return meas

    def streams(self):
        """True outflow, for coupling tests."""
        return {"outflow_t_h": CV * self.valve.pos * np.sqrt(max(self.level, 0.0) / 100)}

    def resume_from(self, values):
        self.level = values.get("LIC-1.PV", self.level)

    def set(self, tag, value):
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


TEMPLATE = Path(__file__).parent / "fixtures" / "toy_physics.md"


def describe():
    return build("Toy tank", "toysim", "One tank with a level controller on the outlet.",
                 [("Tank", f"{AREA} t per % level"), ("DCS scan", f"{DT:.0f} s")], TEMPLATE, CONTROLLERS, TAGS)


UNIT = Unit(name="toysim", title="Toy tank", tags=TAGS, faults=FAULTS, dt=DT, make_plant=Plant, describe=describe,
            actions=ACTIONS)
# A second tank fed by the first one's outflow (streams() -> feed(row)), for coupling and live-site tests.
DOWN = Unit(name="toydown", title="Toy tank, downstream", tags=TAGS, faults=FAULTS, dt=DT, make_plant=Plant,
            describe=describe, actions=ACTIONS)

# viewer layouts
DCS_TOP = [("Tank T-1", [("ctl", "LIC-1"), ("ind", "LV-1.POS"), ("ind", "FI-1")])]
DCS_BOTTOM = [("Outlet", [("ind", "FI-2"), ("ind", "TI-1"), ("ind", "AI-1"), ("ind", "QI-1")])]
PID_INSTRUMENTS = [("ctl", "LIC-1", 200, 200, "r"), ("ind", "FI-1", 80, 120, "r"), ("ind", "FI-2", 380, 330, "r"),
                   ("ind", "TI-1", 200, 300, "l"), ("ind", "AI-1", 500, 300, "r"), ("ind", "QI-1", 500, 380, "r")]
PID_VALVES = [("LV-1", 300, 330, "h", "LIC-1", (0, -16))]
PID_POS_TAGS = {"LV-1": "LV-1.POS"}
