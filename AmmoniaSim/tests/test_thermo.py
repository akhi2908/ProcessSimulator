import math

import pytest

from ammsim import params as P
from ammsim import thermo as T


@pytest.mark.parametrize("t_k", [600, 650, 700, 750, 800])
def test_kinetic_equilibrium_matches_literature(t_k):
    # Kp implied by the Temkin rate law vs Gillespie & Beattie (1930). Real-gas effects at ~200 bar make the
    # true Kp 10-40 % higher than the low-pressure correlation, so accept a factor of 1.5.
    ratio = T.kp_kinetic(t_k) / T.kp_gillespie_beattie(t_k)
    assert 1.0 < ratio < 1.5


def test_rate_changes_sign_at_equilibrium():
    t, p = 723.0, 200.0
    y = T.y_nh3_equilibrium(t, p, 3.0, 0.05)
    rest = 1 - 0.05
    def r(y_nh3):
        n2 = (rest - y_nh3) / 4
        return T.rate(t, n2 * p, 3 * n2 * p, y_nh3 * p, P.F_ACTIVITY)
    assert r(y - 0.01) > 0 > r(y + 0.01)
    assert abs(r(y)) < 1e-3 * abs(r(y - 0.05))


def test_equilibrium_trends():
    assert T.y_nh3_equilibrium(700, 200) > T.y_nh3_equilibrium(750, 200)      # exothermic
    assert T.y_nh3_equilibrium(723, 250) > T.y_nh3_equilibrium(723, 150)      # fewer moles
    assert T.y_nh3_equilibrium(723, 200, 3.0, 0.0) > T.y_nh3_equilibrium(723, 200, 3.0, 0.1)  # inerts


@pytest.mark.parametrize("t_c, p_bar", [(0.0, 4.29), (40.0, 15.55)])
def test_nh3_vapour_pressure(t_c, p_bar):
    assert math.isclose(T.psat_nh3(t_c), p_bar, rel_tol=0.03)   # NIST saturation table
