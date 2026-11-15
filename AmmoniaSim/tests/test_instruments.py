import numpy as np

from ammsim.instruments import CLASSES, InstrumentBank
from ammsim.tags import NAMES, TAGS


def _run(steps=20000, seed=0):
    bank = InstrumentBank(np.random.default_rng(seed), 10.0)
    true = np.array([(t.lo + t.hi) / 2 for t in TAGS])
    return np.array([bank.measure(true) for _ in range(steps)]), true


def test_noise_matches_class():
    m, _ = _run()
    j = NAMES.index("FI-201")
    t = TAGS[j]
    m = m[2000:, j]
    m = m - np.linspace(m[0], m[-1], len(m))           # remove calibration drift
    assert 0.7 < m.std() / (CLASSES["flow"]["noise"] * t.span) < 1.3


def test_quantization():
    m, _ = _run(steps=500)
    j = NAMES.index("PI-501")
    res = CLASSES["pressure"]["res"] * TAGS[j].span
    assert np.allclose(np.round(m[:, j] / res) * res, m[:, j], atol=1e-6)


def test_analyzer_sample_and_hold():
    m, _ = _run(steps=600)
    j = NAMES.index("AI-301")
    changes = np.count_nonzero(np.diff(m[:, j]))
    assert changes <= 600 * 10 / CLASSES["analyzer"]["update"] + 1


def test_status_and_op_pass_through():
    m, true = _run(steps=50)
    for name in ("TIC-301.SP", "TIC-301.OP", "LIC-501.MODE"):
        j = NAMES.index(name)
        assert np.all(m[:, j] == true[j])
