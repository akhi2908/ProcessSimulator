import numpy as np

from plantsim.instruments import CLASSES, InstrumentBank
from toyunit import NAMES, TAGS


def _run(steps=20000, seed=0):
    bank = InstrumentBank(TAGS, np.random.default_rng(seed), 10.0)
    true = np.array([(t.lo + t.hi) / 2 for t in TAGS])
    return np.array([bank.measure(true) for _ in range(steps)]), true


def test_noise_matches_class():
    m, _ = _run()
    j = NAMES.index("FI-1")
    m = m[2000:, j]
    m = m - np.linspace(m[0], m[-1], len(m))           # remove calibration drift
    assert 0.7 < m.std() / (CLASSES["flow"]["noise"] * TAGS[j].span) < 1.3


def test_quantization():
    m, _ = _run(steps=500)
    j = NAMES.index("LIC-1.PV")
    res = CLASSES["level"]["res"] * TAGS[j].span
    assert np.allclose(np.round(m[:, j] / res) * res, m[:, j], atol=1e-6)


def test_analyzer_sample_and_hold():
    m, _ = _run(steps=600)
    j = NAMES.index("AI-1")
    assert np.count_nonzero(np.diff(m[:, j])) <= 600 * 10 / CLASSES["analyzer"]["update"] + 1


def test_lab_result_is_sampled_and_late():
    """Lab tag: one result per update period, reported delay_s after the sample was taken."""
    bank = InstrumentBank(TAGS, np.random.default_rng(1), 10.0)
    j = NAMES.index("QI-1")
    base = np.array([(t.lo + t.hi) / 2 for t in TAGS])
    out = []
    for k in range(int(30 * 3600 / 10)):                 # 30 h; true value steps from 5 to 8 at 7 h
        true = base.copy()
        true[j] = 8.0 if k * 10 >= 7 * 3600 else 5.0
        out.append(bank.measure(true)[j])
    out = np.array(out)
    assert np.count_nonzero(np.diff(out)) <= 30 * 3600 / CLASSES["lab"]["update"] + 1
    # samples every 6 h of a value delayed 1 h: the 12 h sample (of the 11 h value) is the first after the step
    hour = lambda h: out[int(h * 3600 / 10)]
    assert abs(hour(11.5) - 5.0) < 0.5 and abs(hour(12.5) - 8.0) < 0.5


def test_status_and_op_pass_through():
    m, true = _run(steps=50)
    for name in ("LIC-1.SP", "LIC-1.OP", "LIC-1.MODE"):
        j = NAMES.index(name)
        assert np.all(m[:, j] == true[j])


def test_drift_is_reset_by_recalibration():
    """ADR 0010: drift grows as before for the first 30 days, then resets every 60 days (first reset staggered)."""
    import numpy as np
    from plantsim import instruments as I
    from plantsim.tags import Tag
    tags = [Tag(f"AI-{i}", "x", "ppm", 0, 50, "analyzer", "IND") for i in range(20)]
    bank = I.InstrumentBank(tags, np.random.default_rng(1), 3600.0)       # hourly scans
    days = 400
    out = np.array([bank.measure(np.full(len(tags), 25.0)) for _ in range(days * 24)])
    drift = np.abs(out - out[:24].mean(axis=0))                           # minus the first day's level
    worst = I.CLASSES["analyzer"]["drift"] * 50 * I.CAL_PERIOD_DAYS + 1.0  # 60 days of the fastest drift, + noise
    assert drift[30 * 24:].max() < worst
    assert drift[: 30 * 24].max() < I.CLASSES["analyzer"]["drift"] * 50 * 30 + 1.0
    assert len({float(x) for x in bank.cal_first}) == len(tags)                         # staggered
    assert (bank.cal_first >= 30 * 86400).all() and (bank.cal_first < 60 * 86400).all()
