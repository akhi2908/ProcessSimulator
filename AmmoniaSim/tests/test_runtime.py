import time
from pathlib import Path

import pandas as pd
import pytest

from ammsim.cli import main

ROOT = Path(__file__).resolve().parent.parent


@pytest.fixture(scope="module")
def demo_run(tmp_path_factory):
    out = tmp_path_factory.mktemp("runtime") / "demo"
    t0 = time.monotonic()
    main(["generate", str(ROOT / "scenarios" / "demo.yaml"), "--out", str(out)])
    return out, time.monotonic() - t0


@pytest.mark.slow
def test_30_day_generate_under_10_min(demo_run):
    assert demo_run[1] < 600


@pytest.mark.slow
def test_demo_keeps_measurements_off_range_limits(demo_run):
    # A measured tag pinned at its range limit means the scenario drove the plant somewhere physically implausible
    # (e.g. the loop pressure runaway at the old fouling magnitude). Valves may saturate; a few minutes allow spikes.
    wide = pd.read_parquet(demo_run[0] / "historian_60s.parquet")
    tags = pd.read_csv(demo_run[0] / "tags.csv").set_index("tag")
    measured = tags[tags.role.isin(["PV", "IND"]) & ~tags.instrument_class.isin(["valve", "status"])]
    margin = 0.005 * (measured.range_hi - measured.range_lo)
    minutes_at_limit = {t: int(((wide[t] > measured.range_hi[t] - margin[t]) |
                                (wide[t] < measured.range_lo[t] + margin[t])).sum()) for t in measured.index}
    assert {t: m for t, m in minutes_at_limit.items() if m > 10} == {}
