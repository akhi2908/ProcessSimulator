"""The live generator's ranges (PlantSimCore ADR 0008): every fault type at its largest magnitude keeps the plant
physically plausible and the plant recovers when it ends; every distractor action is accepted by the plant."""
import numpy as np
import pytest

from plantsim.scenario import _shape
from ureasim.unit import UNIT

NORMALLY_ZERO = {"FI-103", "FI-105"}   # CO2 vent and NH3 export to ships: zero except during a vent or a ship load
pytestmark = pytest.mark.slow


def run_fault(ftype, scale=1.0):
    """The plant with `ftype` at its largest live magnitude (times scale; 0 = no fault, same disturbances)."""
    live = UNIT.faults[ftype]["live"]
    mag = max(live["magnitude"], key=abs) * scale
    hold = min(live["days"][1], live["ramp_hours"][1] / 24 + 1.0)
    f = dict(start_day=0.5, end_day=0.5 + hold, ramp_hours=live["ramp_hours"][0])
    days = f["end_day"] + 1.0                                   # a day to recover
    plant = UNIT.make_plant(seed=11, start_hour_local=0.0)
    n = int(days * 86400 / UNIT.dt)
    meas = np.empty((n, len(UNIT.tags)))
    for k in range(n):
        plant.apply_faults([(ftype, _shape(k * UNIT.dt / 86400, f) * mag)])
        meas[k] = plant.step()
    return meas


@pytest.mark.parametrize("ftype", [k for k, f in UNIT.faults.items() if "live" in f])
def test_largest_fault_is_plausible_and_recovers(ftype):
    meas, base = run_fault(ftype), run_fault(ftype, scale=0.0)
    assert np.isfinite(meas).all()
    names = UNIT.names
    scan_per_min = int(60 / UNIT.dt)
    for j, t in enumerate(UNIT.tags):                           # no measured tag pinned at a range limit (> 10 min)
        if t.role in ("PV", "IND") and t.cls not in ("valve", "status") and t.name not in NORMALLY_ZERO:
            m = 0.005 * t.span
            assert ((meas[:, j] > t.hi - m) | (meas[:, j] < t.lo + m)).sum() <= 10 * scan_per_min, t.name
    last = slice(-int(3600 / UNIT.dt), None)                    # recovered: in the last hour every controlled PV is
    for t in UNIT.tags:                                         # within 2 % of span of the same plant without the fault
        if t.role == "PV" and t.loop:
            j = names.index(t.name)
            assert abs(meas[last, j].mean() - base[last, j].mean()) < 0.02 * t.span, (ftype, t.name)


def test_every_distractor_action_is_accepted():
    plant = UNIT.make_plant(seed=1, start_hour_local=0.0)
    for a in UNIT.actions:
        if a["tag"].endswith(".MODE"):
            plant.set(a["tag"], 0)
            plant.set(a["tag"], 1)
        else:
            plant.set(a["tag"], 1.0 + plant.step()[UNIT.names.index(a["tag"])])
