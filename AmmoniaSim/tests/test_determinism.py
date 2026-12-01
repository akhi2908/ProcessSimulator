import hashlib
import json

import numpy as np
import pandas as pd

from ammsim import params as P
from ammsim.plant import Plant
from ammsim.unit import UNIT
from plantsim.scenario import Scenario, run
from conftest import REF

GOLDEN = REF / "golden_6h.json"
WATCH = ["PI-501", "TIC-301.OP", "TI-312", "TI-332", "AI-301", "TI-501", "LIC-501.OP", "AIC-502.PV", "FI-502"]


def _digest(meas):
    return hashlib.sha256(np.ascontiguousarray(meas).tobytes()).hexdigest()


def test_same_seed_same_data():
    sc = Scenario(name="d", start=pd.Timestamp("2025-06-01", tz="UTC"), days=0.1, seed=9)
    assert _digest(run(UNIT, sc)[1]) == _digest(run(UNIT, sc)[1])
    sc2 = Scenario(name="d", start=pd.Timestamp("2025-06-01", tz="UTC"), days=0.1, seed=10)
    assert _digest(run(UNIT, sc)[1]) != _digest(run(UNIT, sc2)[1])


def test_golden_snapshot(update_golden):
    pl = Plant(seed=123)
    meas = np.array([pl.step() for _ in range(int(6 * 3600 / P.DT))])
    from ammsim.tags import NAMES
    snap = {t: round(float(meas[-360:, NAMES.index(t)].mean()), 4) for t in WATCH}
    if update_golden or not GOLDEN.exists():
        GOLDEN.write_text(json.dumps(snap, indent=1))
    want = json.loads(GOLDEN.read_text())
    for t in WATCH:
        assert abs(snap[t] - want[t]) <= 1e-3 * max(1.0, abs(want[t])), (t, snap[t], want[t])
