"""Live fault generator (ADR 0008): random faults, operator-action distractors and data artifacts for one unit,
plus optional scripted events. Events are drawn one at a time from a seeded generator as the run reaches them, so a
run is reproducible for a seed and a checkpoint (the pickled Generator) resumes it exactly. Times are days from the
site start; events fall on the unit's scan grid.

Events (dicts), in the scenario's formats with a `kind`:
    fault   type, start_day, end_day, ramp_hours, magnitude
    action  day, tag, value, note
    outage  node, day, minutes
    stuck   tag, day, minutes
    spike   tag, day, sign (+1/-1), frac (fraction of span)
"""
import math

import numpy as np

DEFAULTS = dict(
    random=True,                # draw random events (False: only the script)
    quiet_days=7.0,             # no random events before this day
    fault_gap_days=4.0,         # mean quiet gap after a fault ends (exponential) ...
    fault_gap_min_days=1.0,     # ... and its minimum
    overlap=False,              # True: onsets are spaced by the gap, so faults in one unit may overlap
    action_gap_days=2.0,        # mean gap after a distractor action is reverted
    outages_per_day=0.1, outage_minutes=(20, 90),
    stuck_per_day=0.07, stuck_minutes=(60, 360),
    spikes_per_day=1.0,
)
SCRIPT_KEYS = ("faults", "actions", "outages", "stuck")


class Generator:
    """One unit's event source. config: overrides of DEFAULTS; script: {faults, actions, outages, stuck} in the
    scenario format (days from the site start)."""

    def __init__(self, unit, seed, config=None, script=None, start_day=0.0):
        """start_day: the first day this generator runs (an upgraded site, live ADR 0011): no random event before it
        and scripted events before it are dropped."""
        cfg = {**DEFAULTS, **(config or {})}
        unknown = set(cfg) - set(DEFAULTS)
        if unknown:
            raise ValueError(f"unknown generator settings {sorted(unknown)}; known: {sorted(DEFAULTS)}")
        script = script or {}
        if set(script) - set(SCRIPT_KEYS):
            raise ValueError(f"script keys must be among {SCRIPT_KEYS}")
        for f in script.get("faults", []):
            if f["type"] not in unit.faults:
                raise ValueError(f"unknown fault type {f['type']}; known: {sorted(unit.faults)}")
        self.cfg, self.dt = cfg, unit.dt
        self.faults = {k: f for k, f in unit.faults.items() if "live" in f}
        self.actions = list(unit.actions)
        self.nodes = sorted({t.node for t in unit.tags})
        self.analog = [t.name for t in unit.tags
                       if t.role in ("PV", "IND") and t.cls not in ("analyzer", "lab", "status")]
        self.stuckable = [t.name for t in unit.tags if t.role in ("PV", "IND") and t.cls != "status"]
        self.rng = np.random.default_rng(seed)
        self.queue = sorted(
            [dict(kind="fault", **f) for f in script.get("faults", [])]
            + [dict(kind="action", **a) for a in script.get("actions", [])]
            + [dict(kind="outage", **o) for o in script.get("outages", [])]
            + [dict(kind="stuck", **s) for s in script.get("stuck", [])],
            key=self._day, reverse=True)                          # pop() from the end: earliest first
        self.queue = [e for e in self.queue if self._day(e) >= start_day]
        for e in self.queue:          # scripted events fall on the scans a batch run would use (scenario.run, historian)
            if e["kind"] == "fault":  # a fault's shape is continuous in time: it starts at the first scan after start_day
                e.setdefault("magnitude", unit.faults[e["type"]]["default"])
                e.setdefault("ramp_hours", 0.0)
            elif e["kind"] == "action":
                e["day"] = self._grid(e["day"])
            else:                     # outages and stuck readings start at the nearest scan
                e["day"] = round(e["day"] * 86400 / self.dt) * self.dt / 86400
        q, inf = max(cfg["quiet_days"], start_day), math.inf
        on = cfg["random"]
        self.next = dict(
            fault=q + self._fault_gap() if on and self.faults else inf,
            action=q + self.rng.exponential(cfg["action_gap_days"]) if on and self.actions else inf,
            outage=q + self._poisson(cfg["outages_per_day"]) if on else inf,
            stuck=q + self._poisson(cfg["stuck_per_day"]) if on and self.stuckable else inf,
            spike=q + self._poisson(cfg["spikes_per_day"]) if on and self.analog else inf)
        self.reverts = []                                         # pending (day, tag, value, note)
        self._due = self.due()

    @staticmethod
    def _day(e):
        return e.get("start_day", e.get("day"))

    def _grid(self, day):
        """The first scan at or after `day`."""
        if math.isinf(day):
            return day
        return math.ceil(round(day * 86400 / self.dt, 6)) * self.dt / 86400

    def _poisson(self, per_day):
        return self.rng.exponential(1 / per_day) if per_day > 0 else math.inf

    def _fault_gap(self):
        return max(self.cfg["fault_gap_min_days"], self.rng.exponential(self.cfg["fault_gap_days"]))

    def _uniform(self, lo_hi):
        return float(self.rng.uniform(*lo_hi))

    def due(self):
        """Day of the next event (inf if none)."""
        cands = [self._grid(d) for d in self.next.values()] + [r[0] for r in self.reverts[:1]]
        if self.queue:
            cands.append(self._day(self.queue[-1]))
        return min(cands)

    def poll(self, day, value_of):
        """Events due at or before `day` (call once per scan with the scan's day). value_of(tag) -> the tag's current
        measured value, used for setpoint steps and to skip a MAN spell on a loop that is not in AUTO."""
        if day + 1e-12 < self._due:
            return []
        out = []
        while self._due <= day + 1e-12:
            out.append(self._next_event(value_of))
            self._due = self.due()
        return [e for e in out if e is not None]

    def _next_event(self, value_of):
        grid = {k: self._grid(v) for k, v in self.next.items()}
        kind = min(grid, key=grid.get)
        when = grid[kind]
        if self.reverts and self.reverts[0][0] <= when:
            d, tag, value, note = self.reverts.pop(0)
            return dict(kind="action", day=d, tag=tag, value=value, note=note)
        if self.queue and self._day(self.queue[-1]) <= when:
            return self.queue.pop()
        if kind == "fault":
            ftype = list(self.faults)[self.rng.integers(len(self.faults))]
            live = self.faults[ftype]["live"]
            days = self._uniform(live["days"])
            e = dict(kind="fault", type=ftype, start_day=when, end_day=when + days,
                     ramp_hours=round(self._uniform(live["ramp_hours"]), 2),
                     magnitude=round(self._uniform(live["magnitude"]), 3))
            e["end_day"] = self._grid(e["end_day"])
            base = e["start_day"] if self.cfg["overlap"] else e["end_day"] + 0.5 / 24
            self.next["fault"] = base + self._fault_gap()
            return e
        if kind == "action":
            return self._action(when, value_of)
        if kind == "outage":
            self.next["outage"] = when + self._poisson(self.cfg["outages_per_day"])
            return dict(kind="outage", node=self.nodes[self.rng.integers(len(self.nodes))], day=when,
                        minutes=round(self._uniform(self.cfg["outage_minutes"])))
        if kind == "stuck":
            self.next["stuck"] = when + self._poisson(self.cfg["stuck_per_day"])
            return dict(kind="stuck", tag=self.stuckable[self.rng.integers(len(self.stuckable))], day=when,
                        minutes=round(self._uniform(self.cfg["stuck_minutes"])))
        self.next["spike"] = when + self._poisson(self.cfg["spikes_per_day"])
        return dict(kind="spike", tag=self.analog[self.rng.integers(len(self.analog))], day=when,
                    sign=int(self.rng.choice([-1, 1])), frac=round(self._uniform((0.05, 0.15)), 4))

    def _action(self, when, value_of):
        """A distractor: a setpoint step or a spell in MAN, reverted later. Returns None (and draws the next time) if
        the chosen loop is not in AUTO."""
        a = self.actions[self.rng.integers(len(self.actions))]
        back = self._grid(when + self._uniform(a["hours"]) / 24)
        self.next["action"] = back + self.rng.exponential(self.cfg["action_gap_days"])
        tag = a["tag"]
        if tag.endswith(".MODE"):
            if value_of(tag) != 1:
                return None
            self.reverts.append((back, tag, 1, f"{tag.split('.')[0]} back to AUTO"))
            return dict(kind="action", day=when, tag=tag, value=0, note=a["note"])
        now = float(value_of(tag))
        sign = a.get("sign", 0) or int(self.rng.choice([-1, 1]))
        new = round(now + sign * self._uniform(a["delta"]), 2)
        self.reverts.append((back, tag, round(now, 2), f"{a['note']}: restored"))
        return dict(kind="action", day=when, tag=tag, value=new, note=a["note"])
