"""The ammonia-urea site live (PlantSimCore ADR 0008): two weeks of backfill with random events, the first week quiet.
Needs ammsim installed in this venv (pip install -e ../AmmoniaSim)."""
import json
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

pytest.importorskip("ammsim")
from plantsim.historian import Historian  # noqa: E402
from plantsim.live import LiveSite  # noqa: E402

SITE = Path(__file__).parents[1] / "sites" / "live.yaml"
NORMALLY_ZERO = {"UREA:FI-103", "UREA:FI-105"}   # CO2 vent, NH3 export to ships: zero most of the time
pytestmark = pytest.mark.slow


@pytest.fixture(scope="module")
def run(tmp_path_factory):
    out = tmp_path_factory.mktemp("live") / "site"
    s = LiveSite(SITE, out, backfill_days=14, log=lambda *_: None)
    s.run(until="now")
    return out, s


def test_first_week_quiet_then_events(run):
    out, s = run
    key = json.loads((out / "key" / "answer_key.json").read_text())
    quiet_end = pd.Timestamp(s.s.start_ms, unit="ms", tz="UTC") + pd.Timedelta(days=7)
    times = [pd.Timestamp(e.get("start_utc", e.get("time_utc"))) for u in key["units"].values()
             for e in u["faults"] + u["operator_actions"] + u["artifacts"]["outages"] + u["artifacts"]["stuck"]
             + u["artifacts"]["spikes"]]
    assert times and min(times) >= quiet_end
    assert sum(len(u["operator_actions"]) for u in key["units"].values()) >= 2
    assert sum(len(u["artifacts"]["spikes"]) for u in key["units"].values()) >= 5


def test_measurements_stay_off_range_limits(run):
    h = Historian(run[0] / "site.sqlite")
    tags = h.tags().set_index("tag")
    measured = tags[tags.role.isin(["PV", "IND"]) & ~tags.instrument_class.isin(["valve", "status"])
                    & ~tags.index.isin(NORMALLY_ZERO)]
    pinned = {}
    for t, r in measured.iterrows():
        v = h.query(t, resample="1min").value.dropna()
        m = 0.005 * (r.range_hi - r.range_lo)
        n = int(((v > r.range_hi - m) | (v < r.range_lo + m)).sum())
        if n > 10:
            pinned[t] = n
    assert pinned == {}


def test_urea_feed_follows_the_ammonia_plant(run):
    h = Historian(run[0] / "site.sqlite")
    makeup = h.query("AMM:FIC-101.PV", resample="1h").set_index("timestamp").value
    co2 = h.query("UREA:FI-100", resample="1h").set_index("timestamp").value
    df = pd.concat([makeup, co2], axis=1, keys=["makeup", "co2"]).dropna()
    if df.makeup.std() > 0.5:                     # a makeup rate cut happened: the CO2 supply moved with it
        assert np.corrcoef(df.makeup, df.co2)[0, 1] > 0.8
    assert abs(df.co2.mean() / df.makeup.mean() - 67.3 / 71.0) < 0.05
