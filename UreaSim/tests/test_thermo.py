import math

import pytest

from ureasim import params as P
from ureasim import thermo as T


def test_calibrated_equilibrium_matches_assumed_approach():
    x_eq = T.x_eq(P.T_OUT, P.NC_RATIO, P.HC_RATIO)
    assert math.isclose(x_eq, P.X_CO2_DESIGN / P.APPROACH, rel_tol=1e-9)


def test_dehydration_constant_rises_with_temperature():
    assert T.k_eq(185.0) > T.k_eq(175.0)       # endothermic [WP-U]


@pytest.mark.parametrize("arg, lo, hi", [("t", 170.0, 190.0), ("nc", 2.5, 3.5)])
def test_equilibrium_conversion_rises_with_temperature_and_nh3_excess(arg, lo, hi):
    # [SA02]: conversion increases with NH3/CO2 ratio and temperature
    base = {"t": P.T_OUT, "nc": P.NC_RATIO, "hc": P.HC_RATIO}
    assert T.x_eq(**{**base, arg: lo}) < T.x_eq(**{**base, arg: hi})


def test_equilibrium_conversion_falls_with_water():
    # [SA02]: conversion decreases with H2O/CO2 ratio
    assert T.x_eq(P.T_OUT, P.NC_RATIO, 0.3) > T.x_eq(P.T_OUT, P.NC_RATIO, 0.7)


def test_driving_force_vanishes_at_equilibrium():
    x = T.x_eq(P.T_OUT, P.NC_RATIO, P.HC_RATIO)
    n = {"NH3": P.NC_RATIO - 2, "CO2": 0.0, "H2O": P.HC_RATIO + x, "CARB": 1 - x, "UREA": x}
    assert abs(T.driving_force(n, P.T_OUT)) < 1e-12
    n_low = {**n, "UREA": x - 0.05, "CARB": 1 - x + 0.05, "H2O": P.HC_RATIO + x - 0.05}
    assert T.driving_force(n_low, P.T_OUT) > 0
