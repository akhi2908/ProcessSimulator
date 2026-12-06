"""Live mode's streaming compressor stores exactly the points batch compress() stores (ADR 0008)."""
import numpy as np
import pandas as pd
import pytest

from plantsim.historian import StreamCompressor, compress
from toyunit import TAGS


def _data(n, seed):
    rng = np.random.default_rng(seed)
    data = np.empty((n, len(TAGS)), dtype=np.float32)
    for j, t in enumerate(TAGS):
        if t.cls == "status":
            data[:, j] = np.repeat(rng.integers(0, 3, n // 50 + 1), 50)[:n]
        else:
            data[:, j] = t.lo + t.span * (0.5 + 0.1 * np.sin(np.arange(n) / 200) + np.cumsum(rng.normal(0, 0.002, n)))
    bad = np.zeros(data.shape, dtype=bool)
    for a, m in [(0, 3), (100, 40), (141, 5), (n - 30, 30), (700, 1)]:   # outages, incl. at the start and the end
        bad[a:a + m, rng.integers(0, len(TAGS), 3)] = True
    return data, bad


@pytest.mark.parametrize("seed", [1, 2, 3])
def test_streamed_points_equal_batch_points(seed):
    n = 2000
    data, bad = _data(n, seed)
    times = pd.Timestamp("2025-06-01", tz="UTC") + pd.to_timedelta(np.arange(n) * 10, unit="s")
    batch = compress(data, bad, times, TAGS)
    batch = batch[batch.timestamp < times[-1]]           # batch also forces the last sample; live keeps it as snapshot
    sc, out, i = StreamCompressor(TAGS), [], 0
    rng = np.random.default_rng(seed)
    while i < n:                                          # blocks of 1 to 400 rows
        k = min(n, i + int(rng.integers(1, 400)))
        out.append(sc.push(data[i:k], bad[i:k]))
        i = k
    rows, cols, vals, q = (np.concatenate(x) for x in zip(*out))
    live = pd.DataFrame({"tag": [TAGS[c].name for c in cols], "timestamp": times[rows], "value": vals, "quality": q})
    key = ["timestamp", "tag"]
    a = batch.sort_values(key).reset_index(drop=True)
    b = live.sort_values(key).reset_index(drop=True)
    assert len(a) == len(b) and (a.tag == b.tag).all() and (a.timestamp == b.timestamp).all()
    assert (a.quality.to_numpy() == b.quality.to_numpy()).all()
    assert np.array_equal(a.value.to_numpy(), b.value.to_numpy(), equal_nan=True)
