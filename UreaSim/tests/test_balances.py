import pytest

from ureasim import loop as L
from ureasim import params as P


def atoms(streams):
    return [sum(s[c] * P.ATOMS[c][i] for s in streams for c in P.COMP) for i in range(4)]


@pytest.mark.parametrize("load", [1.0, 0.7, 1.1])
def test_loop_atom_balances_close(load):
    s = L.solve(load=load)
    fresh = {**L.ZERO, "NH3": s["fresh_nh3"], "CO2": s["fresh_co2"]}
    a_in = atoms([fresh, s["lp_return"]])
    a_out = atoms([s["stripper_liquid"]])
    for i, name in enumerate("NCHO"):
        assert a_out[i] == pytest.approx(a_in[i], rel=1e-3), name                       # PLAN: 0.1 %


@pytest.mark.parametrize("unit", ["stripper", "condenser"])
def test_unit_atom_balances_close(unit):
    s = L.solve()
    if unit == "stripper":
        ins, outs = [s["reactor_out"], {**L.ZERO, "CO2": s["fresh_co2"]}], [s["stripper_gas"], s["stripper_liquid"]]
    else:
        ins = [s["stripper_gas"], s["scrubber_liquid"], {**L.ZERO, "NH3": s["fresh_nh3"]}]
        outs = [s["reactor_feed"]]
    for a, b in zip(atoms(ins), atoms(outs)):
        assert b == pytest.approx(a, rel=1e-9)
