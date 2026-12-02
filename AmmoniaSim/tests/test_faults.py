"""Each fault moves its evidence tags the expected way. Six hours of normal operation, then the fault for
18 hours; compare the last 6 hours with the 6 hours before the fault."""
import numpy as np
import pandas as pd
import pytest

from ammsim.unit import UNIT
from plantsim.scenario import Scenario, run
from ammsim.tags import NAMES

# fault type -> list of (tag, expected sign of change, minimum absolute change)
EXPECT = {
    "oxygenate_slip": [("AI-103", +1, 5.0), ("PI-501", +1, 2.0), ("TI-311", -1, 20.0)],   # hot spot moves down bed 1
    "cooler_fouling": [("TI-404", +1, 3.0), ("TI-501", +1, 3.0), ("PI-501", +1, 2.0)],
    "makeup_hn_upset": [("AI-101", -1, 0.1), ("AIC-502.OP", +1, 20.0)],
    "level_transmitter_bias": [("FI-502", 0, 0.0)],   # level loop holds the biased PV; checked below
    "valve_stiction": [],                              # checked below
}


def _run(ftype):
    sc = Scenario(name=ftype, start=pd.Timestamp("2025-06-01", tz="UTC"), days=1.0, seed=11,
                  faults=[dict(type=ftype, start_day=0.25, end_day=1.5, ramp_hours=2)])
    times, meas, key = run(UNIT, sc)
    n6 = int(6 * 3600 / 10)
    return meas[:n6], meas[-n6:], meas[n6:], key


@pytest.mark.parametrize("ftype", sorted(EXPECT))
def test_fault_signature(ftype):
    before, after, during, key = _run(ftype)
    assert key["faults"][0]["type"] == ftype and key["faults"][0]["evidence_tags"]
    for tag, sign, size in EXPECT[ftype]:
        j = NAMES.index(tag)
        d = after[:, j].mean() - before[:, j].mean()
        if sign:
            assert np.sign(d) == sign and abs(d) >= size, (tag, d)
    if ftype == "valve_stiction":
        op, pos = NAMES.index("TIC-302.OP"), NAMES.index("TV-302.POS")
        err_before = np.abs(before[:, pos] - before[:, op]).mean()
        err_after = np.abs(after[:, pos] - after[:, op]).mean()
        assert err_after > 3 * err_before
    if ftype == "level_transmitter_bias":
        j = NAMES.index("LIC-501.PV")
        assert abs(after[:, j].mean() - 50.0) < 2.0          # measured level still at setpoint


def test_level_bias_lowers_true_level():
    from ammsim.plant import Plant
    pl = Plant(seed=2)
    for _ in range(2000):
        pl.step()
    true_before = pl.loop.out["level_pct"]
    pl.mod["bias"] = {"LIC-501.PV": 8.0}
    for _ in range(8000):
        pl.step()
    assert pl.loop.out["level_pct"] < true_before - 6.0
