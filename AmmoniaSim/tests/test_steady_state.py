import numpy as np
import pytest

from ammsim import thermo as T
from ammsim.converter import simulate_open_loop
from conftest import ref

AS = ref("as08.yaml")


@pytest.fixture(scope="module")
def nominal():
    return simulate_open_loop(p_bar=204.0, hours=3)


def test_converter_matches_as08(nominal):
    _, _, (t_pre, (t_in, t_out, f)) = nominal
    assert abs(t_pre - AS["preheater_cold_out_degC"]["value"]) < AS["preheater_cold_out_degC"]["tol"]
    for got, want in zip(t_in - 273.15, AS["bed_in_degC"]["value"]):
        assert abs(got - want) < AS["bed_in_degC"]["tol"]
    for got, want in zip(t_out - 273.15, AS["bed_out_degC"]["value"]):
        assert abs(got - want) < AS["bed_out_degC"]["tol"]
    y = f[2] / f.sum()
    assert abs(y - AS["converter_out_nh3_molfrac"]["value"]) < AS["converter_out_nh3_molfrac"]["tol"]


def test_outlet_not_beyond_equilibrium(nominal):
    _, _, (_, (_, t_out, f)) = nominal
    y = f / f.sum()
    y_eq = T.y_nh3_equilibrium(t_out[2], 204.0, y[0] / y[1], y[3] + y[4])
    assert y[2] <= y_eq + 1e-4


def test_cells_never_beyond_equilibrium():
    # march the nominal converter and check every cell outlet against equilibrium at that cell's temperature
    from ammsim import converter as C, params as P
    t_cat, _, _ = simulate_open_loop(p_bar=204.0, hours=1)
    y0 = np.array([P.LOOP_Y[c] for c in P.COMP])
    f = P.RECYCLE_KMOLH / 3600 * y0 * (1 - sum(P.QUENCH_FRAC) + P.QUENCH_FRAC[0])
    for j in range(t_cat.shape[1]):
        cell = t_cat[0, j:j + 1].copy()
        C._bed(cell, f, cell[0], 204.0, 1e-9, C.CELL_MASS[0], P.F_ACTIVITY)   # dt ~ 0: temperature frozen
        y = f / f.sum()
        assert y[2] <= T.y_nh3_equilibrium(cell[0], 204.0, y[0] / y[1], y[3] + y[4]) + 1e-4


def test_conversion_trends():
    def y_out(p_bar, **kw):
        _, _, (_, (_, _, f)) = simulate_open_loop(p_bar=p_bar, hours=2, **kw)
        return f[2] / f.sum()
    assert y_out(220.0) > y_out(190.0)                       # pressure raises conversion
    assert y_out(204.0, f_act=100.0) <= y_out(204.0) + 1e-4  # lower activity never raises it
