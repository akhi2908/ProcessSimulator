"""The one interface every unit simulator implements."""
from dataclasses import dataclass
from typing import Callable


@dataclass(frozen=True)
class Unit:
    """name: CLI program name ("ammsim"); title: "Ammonia synthesis loop"; tags: the unit's tag list;
    faults: fault type -> dict(default, units, cause, evidence) and, for types the live fault generator may draw,
    live=dict(magnitude=(lo, hi), ramp_hours=(lo, hi), days=(lo, hi)); dt: DCS scan / step, s;
    make_plant(seed, start_hour_local) -> Plant; describe() -> PROCESS_DESCRIPTION.md text; actions: operator
    actions the live generator may make as distractors (plantsim.faultgen): dict(tag, delta=(lo, hi), sign=+1, -1
    or 0 for either, hours=(lo, hi), note) is a setpoint step reverted after `hours`; dict(tag="<loop>.MODE",
    hours=(lo, hi), note) is a spell in MAN.

    A downstream unit's make_plant also takes streams=: the upstream run's true streams (one row per minute from
    the scenario start, plantsim.streams.read), passed only when the scenario names an upstream run. Its plant also
    has feed(row): in live mode, the upstream plant's streams() for the current minute, given before the step.

    A Plant has step() -> measured tag vector (unit.tags order), set(tag, value) for operator entries and
    apply_faults([(fault_type, magnitude), ...]) called before every step with each scenario fault's
    current magnitude (0 outside its window). An upstream plant has streams() -> dict of true stream values.
    Optional: resume_from(values) -> None, values = {tag: last measured value} of the run being upgraded
    (`plantsim live --upgrade`, ADR 0011): set slow states that control doesn't restore, such as an inventory."""
    name: str
    title: str
    tags: list
    faults: dict
    dt: float
    make_plant: Callable
    describe: Callable
    actions: tuple = ()

    @property
    def names(self):
        return [t.name for t in self.tags]
