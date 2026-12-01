"""Scenario: duration, seed, faults, operator actions and data artifacts. Runs a unit's plant and returns the
measured data plus the answer key."""
import hashlib
import json
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
import pandas as pd
import yaml

from . import streams as ST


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
    upstream: str | None = None                     # upstream run folder, relative to the scenario file (ADR 0004)

    @classmethod
    def load(cls, path, faults):
        """faults: the unit's fault table; unknown fault types are rejected."""
        d = yaml.safe_load(open(path))
        d["start"] = pd.Timestamp(d["start"]).tz_convert("UTC") if pd.Timestamp(d["start"]).tz else \
            pd.Timestamp(d["start"]).tz_localize("UTC")
        for f in d.get("faults", []):
            if f["type"] not in faults:
                raise ValueError(f"unknown fault type {f['type']}; known: {sorted(faults)}")
        if d.get("upstream"):
            d["upstream"] = str(Path(path).parent / d["upstream"])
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


def run(unit, sc: Scenario, progress=None, streams=None):
    """Simulate the scenario. Returns (times, measured array [n_steps x n_tags], answer_key dict).
    streams: a list; if given and the plant has streams(), one row of true stream values per minute is appended
    (see plantsim.streams)."""
    hour0 = (sc.start.hour + sc.start.minute / 60 + sc.utc_offset_hours) % 24
    if sc.upstream:   # downstream unit: the upstream run's true streams, checked to cover this scenario
        plant = unit.make_plant(seed=sc.seed, start_hour_local=hour0,
                                streams=ST.read(sc.upstream, sc.start, sc.days))
    else:
        plant = unit.make_plant(seed=sc.seed, start_hour_local=hour0)
    n = int(round(sc.days * 86400 / unit.dt))
    meas = np.empty((n, len(unit.tags)), dtype=np.float32)
    actions = sorted(sc.actions, key=lambda a: a["day"])
    ai = 0
    per_day = int(round(86400 / unit.dt))
    per_min = int(round(60 / unit.dt))
    export = streams is not None and hasattr(plant, "streams")
    for k in range(n):
        t_day = k * unit.dt / 86400
        while ai < len(actions) and actions[ai]["day"] <= t_day:
            plant.set(actions[ai]["tag"], actions[ai]["value"])
            ai += 1
        plant.apply_faults([(f["type"], _shape(t_day, f) * f.get("magnitude", unit.faults[f["type"]]["default"]))
                            for f in sc.faults])
        if export and k % per_min == 0:   # before the step: the plant's state at time k
            streams.append({"timestamp": sc.start + pd.Timedelta(seconds=k * unit.dt), **plant.streams()})
        meas[k] = plant.step()
        if progress and k % per_day == 0:
            progress(t_day)
    times = sc.start + pd.to_timedelta(np.arange(n) * unit.dt, unit="s")
    return times, meas, answer_key(sc, unit.faults)


def _upstream_record(run_dir):
    """Which upstream run drove this one: its scenario and seed, and a hash of the exact streams used."""
    run_dir = Path(run_dir)
    up = json.loads((run_dir / "key" / "answer_key.json").read_text())
    return {"scenario": up["scenario"], "seed": up["seed"],
            "streams_sha256": hashlib.sha256((run_dir / "key" / ST.FILE).read_bytes()).hexdigest()}


def answer_key(sc: Scenario, faults):
    iso = lambda day: sc.at(day).round("s").strftime("%Y-%m-%dT%H:%M:%SZ")
    key = {
        "scenario": sc.name, "seed": sc.seed, "start": iso(0), "end": iso(sc.days),
        "faults": [dict(type=f["type"], start_utc=iso(f["start_day"]), end_utc=iso(f["end_day"]),
                        magnitude=f.get("magnitude", faults[f["type"]]["default"]),
                        magnitude_units=faults[f["type"]]["units"],
                        onset_ramp_hours=f.get("ramp_hours", 0.0),
                        root_cause=faults[f["type"]]["cause"], evidence_tags=faults[f["type"]]["evidence"])
                   for f in sc.faults],
        "operator_actions": [dict(time_utc=iso(a["day"]), tag=a["tag"], value=a["value"], note=a.get("note", ""))
                             for a in sc.actions],
        "artifacts": {"outages": [dict(node=o["node"], start_utc=iso(o["day"]), minutes=o["minutes"]) for o in sc.outages],
                      "stuck": [dict(tag=s["tag"], start_utc=iso(s["day"]), minutes=s["minutes"]) for s in sc.stuck],
                      "spikes_per_day": sc.spikes_per_day},
    }
    if sc.upstream:
        key["upstream"] = _upstream_record(sc.upstream)
    return key
