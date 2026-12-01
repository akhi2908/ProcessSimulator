"""The one interface every unit simulator implements."""
from dataclasses import dataclass
from typing import Callable


@dataclass(frozen=True)
class Unit:
    """name: CLI program name ("ammsim"); title: "Ammonia synthesis loop"; tags: the unit's tag list;
    faults: fault type -> dict(default, units, cause, evidence); dt: DCS scan / step, s;
    make_plant(seed, start_hour_local) -> Plant; describe() -> PROCESS_DESCRIPTION.md text.

    A Plant has step() -> measured tag vector (unit.tags order), set(tag, value) for operator entries and
    apply_faults([(fault_type, magnitude), ...]) called before every step with each scenario fault's
    current magnitude (0 outside its window)."""
    name: str
    title: str
    tags: list
    faults: dict
    dt: float
    make_plant: Callable
    describe: Callable

    @property
    def names(self):
        return [t.name for t in self.tags]
