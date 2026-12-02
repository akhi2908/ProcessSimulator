import hashlib

import numpy as np
import pandas as pd
import pytest

from conftest import FIX
from plantsim.scenario import Scenario, _shape, run
from toyunit import FAULTS, NAMES, UNIT


def test_shape_ramps_holds_and_ends():
    f = dict(start_day=1.0, end_day=2.0, ramp_hours=12)
    assert _shape(0.9, f) == 0.0
    assert _shape(1.25, f) == pytest.approx(0.5)
    assert _shape(1.9, f) == 1.0
    assert _shape(2.0 + 0.25 / 24, f) == pytest.approx(0.5)
    assert _shape(2.1, f) == 0.0


def test_unknown_fault_rejected(tmp_path):
    p = tmp_path / "s.yaml"
    p.write_text("name: x\nstart: 2025-01-01T00:00:00Z\ndays: 1\nfaults:\n  - {type: nope, start_day: 0, end_day: 1}\n")
    with pytest.raises(ValueError, match="unknown fault type nope"):
        Scenario.load(p, FAULTS)


def test_run_applies_actions_and_faults():
    sc = Scenario.load(FIX / "toy.yaml", FAULTS)
    times, meas, key = run(UNIT, sc)
    assert meas.shape == (int(0.25 * 8640), len(NAMES)) and len(times) == len(meas)
    sp = meas[:, NAMES.index("LIC-1.SP")]
    k = int(0.10 * 8640)
    assert sp[k - 1] == 50.0 and sp[k] == 55.0
    fin = pd.Series(meas[:, NAMES.index("FI-1")])
    during, before = fin[int(0.18 * 8640):int(0.2 * 8640)].mean(), fin[int(0.12 * 8640):int(0.15 * 8640)].mean()
    assert during - before == pytest.approx(10.0, abs=2.0)
    assert key["faults"][0]["root_cause"] == FAULTS["inflow_step"]["cause"]
    assert key["faults"][0]["start_utc"] == "2025-06-01T03:36:00Z"
    assert key["operator_actions"][0]["tag"] == "LIC-1.SP"


def test_same_seed_same_data():
    digest = lambda sc: hashlib.sha256(np.ascontiguousarray(run(UNIT, sc)[1]).tobytes()).hexdigest()
    sc = Scenario(name="d", start=pd.Timestamp("2025-06-01", tz="UTC"), days=0.05, seed=9)
    assert digest(sc) == digest(sc)
    assert digest(sc) != digest(Scenario(name="d", start=sc.start, days=0.05, seed=10))
