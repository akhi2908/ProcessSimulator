"""Scenario: duration, seed, faults, operator actions and data artifacts. Runs the plant and returns the
measured data plus the answer key."""
from dataclasses import dataclass, field

import numpy as np
import pandas as pd
import yaml

from . import params as P
from .plant import Plant
from .tags import NAMES

# Each fault type: plant modifier it drives, default magnitude, root cause text, evidence tags.
FAULTS = {
    "oxygenate_slip": dict(
        default=15.0, units="ppm added CO + CO2",
        cause="Oxygenate (CO + CO2) slip in the makeup gas from the front end, temporarily poisoning converter "
              "bed 1 catalyst",
        evidence=["AI-103", "TI-311", "TI-312", "PI-501", "AI-301"]),
    "cooler_fouling": dict(
        default=0.5, units="fraction of water cooler UA lost",
        cause="Cooling-water side fouling of water cooler H-583, reducing its duty so the separator runs warmer",
        evidence=["TI-404", "TI-501", "TI-405", "TI-406", "AI-503", "PI-501"]),
    "valve_stiction": dict(
        default=2.0, units="% stick-slip deadband on TV-302",
        cause="Quench valve TV-302 sticking (stick-slip): stem holds while the demand moves, then jumps",
        evidence=["TV-302.POS", "TIC-302.OP", "TIC-302.PV"]),
    "makeup_hn_upset": dict(
        default=-0.3, units="change in makeup H2/N2 ratio",
        cause="Excess process air in the front end: makeup gas H2/N2 ratio fell below target, beyond the range "
              "of the AIC-502 trim",
        evidence=["AI-101", "AIC-502.PV", "AIC-502.OP", "PI-501", "AI-301"]),
    "level_transmitter_bias": dict(
        default=8.0, units="% level bias on LIC-501.PV",
        cause="Separator level transmitter LT-501 (LIC-501.PV) drifting high, so LIC-501 lowers the real level",
        evidence=["LIC-501.PV", "LV-501.POS", "FI-502"]),
}


@dataclass
class Scenario:
    name: str
    start: pd.Timestamp
    days: float
    seed: int = 0
    utc_offset_hours: float = 0.0
    faults: list = field(default_factory=list)      # {type, start_day, end_day, ramp_hours, magnitude}
    actions: list = field(default_factory=list)     # {day, tag, value, note}
    outages: list = field(default_factory=list)     # {node, day, minutes}
    stuck: list = field(default_factory=list)       # {tag, day, minutes}
    spikes_per_day: float = 0.0

    @classmethod
    def load(cls, path):
        d = yaml.safe_load(open(path))
        d["start"] = pd.Timestamp(d["start"]).tz_convert("UTC") if pd.Timestamp(d["start"]).tz else \
            pd.Timestamp(d["start"]).tz_localize("UTC")
        for f in d.get("faults", []):
            if f["type"] not in FAULTS:
                raise ValueError(f"unknown fault type {f['type']}; known: {sorted(FAULTS)}")
        return cls(**d)

    def at(self, day):
        return self.start + pd.Timedelta(days=day)


def _shape(t_day, f):
    """0..1 fault severity: linear ramp up from start over ramp_hours, hold, 30 min ramp down at end."""
    s, e = f["start_day"], f["end_day"]
    ramp = max(f.get("ramp_hours", 0.0) / 24, 1e-9)
    down = 0.5 / 24
    if t_day < s or t_day > e + down:
        return 0.0
    if t_day > e:
        return 1.0 - (t_day - e) / down
    return min(1.0, (t_day - s) / ramp)


def run(sc: Scenario, progress=None):
    """Simulate the scenario. Returns (times, measured array [n_steps x n_tags], answer_key dict)."""
    hour0 = (sc.start.hour + sc.start.minute / 60 + sc.utc_offset_hours) % 24
    plant = Plant(seed=sc.seed, start_hour_local=hour0)
    n = int(round(sc.days * 86400 / P.DT))
    meas = np.empty((n, len(NAMES)), dtype=np.float32)
    actions = sorted(sc.actions, key=lambda a: a["day"])
    ai = 0
    for k in range(n):
        t_day = k * P.DT / 86400
        while ai < len(actions) and actions[ai]["day"] <= t_day:
            plant.set(actions[ai]["tag"], actions[ai]["value"])
            ai += 1
        m = dict(oxygenates_add=0.0, cooler_ua_loss=0.0, hn_delta=0.0, stiction={}, bias={})
        for f in sc.faults:
            x = _shape(t_day, f) * f.get("magnitude", FAULTS[f["type"]]["default"])
            if f["type"] == "oxygenate_slip":
                m["oxygenates_add"] += x
            elif f["type"] == "cooler_fouling":
                m["cooler_ua_loss"] += x
            elif f["type"] == "makeup_hn_upset":
                m["hn_delta"] += x
            elif f["type"] == "valve_stiction" and x > 0:
                m["stiction"]["TV-302"] = x
            elif f["type"] == "level_transmitter_bias":
                m["bias"]["LIC-501.PV"] = x
        plant.mod = m
        meas[k] = plant.step()
        if progress and k % 8640 == 0:
            progress(t_day)
    times = sc.start + pd.to_timedelta(np.arange(n) * P.DT, unit="s")
    return times, meas, answer_key(sc)


def answer_key(sc: Scenario):
    iso = lambda day: sc.at(day).round("s").strftime("%Y-%m-%dT%H:%M:%SZ")
    return {
        "scenario": sc.name, "seed": sc.seed, "start": iso(0), "end": iso(sc.days),
        "faults": [dict(type=f["type"], start_utc=iso(f["start_day"]), end_utc=iso(f["end_day"]),
                        magnitude=f.get("magnitude", FAULTS[f["type"]]["default"]),
                        magnitude_units=FAULTS[f["type"]]["units"],
                        onset_ramp_hours=f.get("ramp_hours", 0.0),
                        root_cause=FAULTS[f["type"]]["cause"], evidence_tags=FAULTS[f["type"]]["evidence"])
                   for f in sc.faults],
        "operator_actions": [dict(time_utc=iso(a["day"]), tag=a["tag"], value=a["value"], note=a.get("note", ""))
                             for a in sc.actions],
        "artifacts": {"outages": [dict(node=o["node"], start_utc=iso(o["day"]), minutes=o["minutes"]) for o in sc.outages],
                      "stuck": [dict(tag=s["tag"], start_utc=iso(s["day"]), minutes=s["minutes"]) for s in sc.stuck],
                      "spikes_per_day": sc.spikes_per_day},
    }
