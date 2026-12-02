import pytest

from ureasim import params as P
from ureasim import reactor as RX
from ureasim import thermo as T


@pytest.fixture(scope="module")
def design():
    feed, t_in = RX.design_feed()
    return feed, t_in, RX.run(feed, t_in)


def co2_in(feed):
    return feed["CO2"] + feed["CARB"] + feed["UREA"]


def test_design_conversion_and_outlet_temperature(design):
    feed, _, (out, temps) = design
    assert out["UREA"] / co2_in(feed) == pytest.approx(P.X_CO2_DESIGN, abs=0.005)   # [SA02] ~60 %
    assert 180.0 <= temps[-1] <= 185.0                                              # [SA02] 180-185 degC
    assert temps[-1] == pytest.approx(P.T_OUT, abs=0.5)                             # [OG22 Table 3]


def test_nh3_conversion_matches_independent_literature_value(design):
    feed, _, (out, _) = design
    nh3_in = feed["NH3"] + 2 * (feed["CARB"] + feed["UREA"])
    assert 2 * out["UREA"] / nh3_in == pytest.approx(P.X_NH3_DESIGN, abs=0.01)      # [SA02] 41 %


def test_design_production_rate(design):
    _, _, (out, _) = design
    assert out["UREA"] * P.MW["UREA"] * 3600 * 24 / 1000 == pytest.approx(P.UREA_T_D, rel=0.005)


def test_atom_balances_close(design):
    feed, _, (out, _) = design
    for i in range(4):  # N, C, H, O
        a_in = sum(feed[c] * P.ATOMS[c][i] for c in P.COMP)
        a_out = sum(out[c] * P.ATOMS[c][i] for c in P.COMP)
        assert a_out == pytest.approx(a_in, rel=1e-9)


def test_outlet_below_equilibrium_by_assumed_approach(design):
    feed, _, (out, temps) = design
    x = out["UREA"] / co2_in(feed)
    assert x / T.x_eq(temps[-1], P.NC_RATIO, P.HC_RATIO) == pytest.approx(P.APPROACH, abs=0.01)


def test_heat_of_carbamate_formation_lifts_the_bottom_stage(design):
    _, t_in, (_, temps) = design
    assert temps[0] > t_in and temps[-1] > t_in


@pytest.mark.parametrize("change, direction", [
    (dict(hc=0.6), -1),          # more water: lower conversion [SA02]
    (dict(nc=3.3), +1),          # more NH3 excess: higher conversion [SA02]
    (dict(load=0.7), +1),        # turndown: longer residence, higher conversion
    (dict(load=1.1), -1),
])
def test_conversion_responds_in_the_expected_direction(design, change, direction):
    feed, _, (out, _) = design
    x0 = out["UREA"] / co2_in(feed)
    f2, t2 = RX.design_feed(**change)
    o2, _ = RX.run(f2, t2)
    assert direction * (o2["UREA"] / co2_in(f2) - x0) > 0.002
