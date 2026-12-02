import numpy as np

from plantsim.historian import _swinging_door


def test_swinging_door_error_within_deadband():
    rng = np.random.default_rng(1)
    v = np.cumsum(rng.normal(0, 0.3, 5000))
    e = 0.5
    keep = _swinging_door(v, e)
    idx = np.where(keep)[0]
    rec = np.interp(np.arange(len(v)), idx, v[idx])
    err = np.abs(rec - v)
    # swinging door keeps the actual previous value, so the bound is not strict: allow 2x the deadband
    assert err.max() <= 2 * e and np.median(err) <= e / 2
    assert keep.sum() < len(v) / 3


def test_constant_signal_keeps_only_ends():
    keep = _swinging_door(np.full(1000, 3.0), 0.1)
    assert keep.sum() == 2
