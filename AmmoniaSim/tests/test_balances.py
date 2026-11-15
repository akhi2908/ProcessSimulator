import numpy as np

from ammsim import params as P
from ammsim.loop import Inputs, Loop


def test_atom_balances_close_over_24h():
    loop, u = Loop(), Inputs()
    loop.step(u)
    n0 = np.array(loop.n)
    acc = {k: np.zeros(5) for k in ("feed_n", "liq_n", "purge_n")}
    steps = int(24 * 3600 / P.DT)
    for _ in range(steps):
        o = loop.step(u)
        for k in acc:
            acc[k] += np.array(o[k]) * P.DT / 3600.0    # kmol
    dn = np.array(loop.n) - n0
    # atoms per component (H2, N2, NH3, CH4, Ar)
    atoms = {"N": np.array([0, 2, 1, 0, 0]), "H": np.array([2, 0, 3, 4, 0]), "Ar": np.array([0, 0, 0, 0, 1]),
             "C": np.array([0, 0, 0, 1, 0])}
    for name, a in atoms.items():
        inflow = a @ acc["feed_n"]
        residual = inflow - a @ acc["liq_n"] - a @ acc["purge_n"] - a @ dn
        assert abs(residual) <= 1e-3 * inflow, name
