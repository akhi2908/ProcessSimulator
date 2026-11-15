import numpy as np
import pytest

from ammsim import params as P
from ammsim.plant import CONTROLLERS, Plant
from ammsim.tags import NAMES
from conftest import ref

AS = ref("as08.yaml")
TOL = {"FIC-101": 1.0, "TIC-301": 1.0, "TIC-302": 1.0, "TIC-303": 1.0, "LIC-501": 2.0, "FIC-503": 2.0,
       "AIC-502": 0.08}


@pytest.fixture(scope="module")
def day():
    pl = Plant(seed=5)
    return np.array([pl.step() for _ in range(int(24 * 3600 / P.DT))])


def test_loops_hold_setpoint(day):
    last = day[len(day) // 2:]
    for loop, tol in TOL.items():
        pv = last[:, NAMES.index(f"{loop}.PV")].mean()
        assert abs(pv - CONTROLLERS[loop]["sp"]) < tol, loop


def test_loop_near_design_point(day):
    last = day[len(day) // 2:]
    p = last[:, NAMES.index("PI-501")].mean() + 1.013
    assert abs(p - AS["loop_pressure_bar"]["value"]) < AS["loop_pressure_bar"]["tol"]
    t = last[:, NAMES.index("TI-501")].mean()
    assert abs(t - AS["separator_degC"]["value"]) < AS["separator_degC"]["tol"]
    assert 24.0 < last[:, NAMES.index("AI-301")].mean() < 28.0
