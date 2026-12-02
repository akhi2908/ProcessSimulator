import numpy as np
import pytest

from ammsim import params as P
from ammsim.converter import simulate_open_loop
from conftest import ref

MS = ref("ms98.yaml")


def _period_min(x, dt=10.0):
    d = x - x.mean()
    up = np.where(np.diff(np.sign(d)) > 0)[0]
    return np.diff(up).mean() * dt / 60 if len(up) > 2 else np.nan


@pytest.mark.slow
def test_reduced_activity_gives_limit_cycle():
    _, trace, _ = simulate_open_loop(p_bar=204.0, hours=5, f_act=P.F_ACTIVITY * MS["reduced_activity_fraction"])
    last = trace[-360:]
    assert last.max() - last.min() > MS["min_peak_to_peak_K"]
    lo, hi = MS["period_min"]
    assert lo < _period_min(last) < hi


@pytest.mark.slow
def test_design_activity_is_stable():
    _, trace, _ = simulate_open_loop(p_bar=204.0, hours=5)
    assert trace[-360:].std() < MS["stable_std_K"]
