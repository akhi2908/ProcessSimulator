import numpy as np
import pytest

from ureasim import params as P
from ureasim.plant import CONTROLLERS, Plant
from ureasim.tags import NAMES

TOL = {"PIC-100": 0.02, "AIC-201": 0.01, "FIC-102": 0.5, "PIC-201": 0.5, "FIC-301": 0.5, "LIC-301": 2.0, "LIC-501": 2.0,
       "FIC-502": 0.3, "LIC-601": 2.0, "TIC-701": 0.5, "PIC-701": 1.0}


@pytest.fixture(scope="module")
def day():
    pl = Plant(seed=5)
    return np.array([pl.step() for _ in range(int(24 * 3600 / P.DT))])


def col(d, tag):
    return d[:, NAMES.index(tag)]


def test_finite(day):
    assert np.isfinite(day).all()


def test_loops_hold_setpoint(day):
    last = day[len(day) // 2:]
    assert set(TOL) == set(CONTROLLERS)
    for loop, tol in TOL.items():
        assert abs(col(last, f"{loop}.PV").mean() - CONTROLLERS[loop]["sp"]) < tol, loop
        assert 5 < col(day, f"{loop}.OP").min() and col(day, f"{loop}.OP").max() < 95, loop   # never saturates


def test_plant_near_design_point(day):
    last = day[len(day) // 2:]
    assert col(last, "TI-203").mean() == pytest.approx(P.T_OUT, abs=1.0)
    assert col(last, "AI-701").mean() == pytest.approx(P.MELT_WT, abs=0.05)
    assert col(last, "FI-702").mean() * 24 == pytest.approx(P.UREA_T_D, rel=0.01)
