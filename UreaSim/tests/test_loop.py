import pytest

from ureasim import loop as L
from ureasim import params as P
from ureasim import reactor as RX


@pytest.fixture(scope="module")
def design():
    return L.solve()


def test_converges_to_the_reactor_design_point(design):
    feed, _ = RX.design_feed()
    for c in P.COMP:
        assert design["reactor_feed"][c] == pytest.approx(feed[c], rel=1e-6, abs=1e-12)
    assert design["iterations"] < 200


def test_production_equals_fresh_co2(design):
    assert design["stripper_liquid"]["UREA"] == pytest.approx(design["fresh_co2"], rel=1e-6)
    t_d = design["stripper_liquid"]["UREA"] * P.MW["UREA"] * 86.4
    assert t_d == pytest.approx(P.UREA_T_D, rel=1e-4)


def test_stripper_decomposes_the_assumed_share(design):
    out = design["reactor_out"]
    assert design["stripper_liquid"]["CARB"] == pytest.approx((1 - P.STRIP_EFF) * out["CARB"], rel=1e-9)
    assert design["stripper_liquid"]["NH3"] == 0 and design["stripper_liquid"]["CO2"] == 0


def test_stripper_duty_from_decomposition_share(design):
    decomposed = P.STRIP_EFF * design["reactor_out"]["CARB"]
    q = -P.DH_CARB * 1e3 * decomposed / P.STRIP_DECOMP_SHARE           # [SA02] ~75 % goes to decomposition
    assert design["q_stripper_w"] == pytest.approx(q, rel=1e-9)
    assert design["q_condenser_w"] > 0


def test_condenser_leaves_the_calibrated_share_of_co2_uncondensed(design):
    f = design["reactor_feed"]
    assert f["CO2"] / (f["CO2"] + f["CARB"]) == pytest.approx(RX.F_GAS, rel=1e-9)


@pytest.mark.parametrize("load", [0.7, 1.1])
def test_converges_off_design(load):
    s = L.solve(load=load)
    assert s["iterations"] < 200
    assert s["stripper_liquid"]["UREA"] == pytest.approx(s["fresh_co2"], rel=1e-6)
