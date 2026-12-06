"""Milestone 8: the 30-day coupled demo. Needs AmmoniaSim's demo run in ../AmmoniaSim/runs/demo (skipped otherwise)."""
import json
import time
from pathlib import Path

import pandas as pd
import pytest
import yaml

from ureasim.cli import main

ROOT = Path(__file__).resolve().parent.parent
SCENARIO = ROOT / "scenarios" / "demo.yaml"
UPSTREAM = (SCENARIO.parent / yaml.safe_load(SCENARIO.read_text())["upstream"]).resolve()
NORMALLY_ZERO = {"FI-103", "FI-105"}   # CO2 vent and NH3 export to ships: zero except during a vent or a ship load

pytestmark = [pytest.mark.slow,
              pytest.mark.skipif(not (UPSTREAM / "key" / "site_streams.parquet").exists(),
                                 reason="needs AmmoniaSim's demo run (ammsim generate scenarios/demo.yaml)")]


@pytest.fixture(scope="module")
def demo_run(tmp_path_factory):
    out = tmp_path_factory.mktemp("runtime") / "demo"
    t0 = time.monotonic()
    main(["generate", str(SCENARIO), "--out", str(out)])
    return out, time.monotonic() - t0


def test_30_day_generate_under_10_min(demo_run):
    assert demo_run[1] < 600


def test_demo_keeps_measurements_off_range_limits(demo_run):
    # As AmmoniaSim's guard: a measured tag pinned at its range limit means the scenario drove the plant somewhere
    # physically implausible. Valves may saturate; a few minutes allow spikes.
    wide = pd.read_parquet(demo_run[0] / "historian_60s.parquet")
    tags = pd.read_csv(demo_run[0] / "tags.csv").set_index("tag")
    measured = tags[tags.role.isin(["PV", "IND"]) & ~tags.instrument_class.isin(["valve", "status"])
                    & ~tags.index.isin(NORMALLY_ZERO)]
    margin = 0.005 * (measured.range_hi - measured.range_lo)
    minutes_at_limit = {t: int(((wide[t] > measured.range_hi[t] - margin[t]) |
                                (wide[t] < measured.range_lo[t] + margin[t])).sum()) for t in measured.index}
    assert {t: m for t, m in minutes_at_limit.items() if m > 10} == {}


def test_answer_key_records_faults_and_upstream(demo_run):
    key = json.loads((demo_run[0] / "key" / "answer_key.json").read_text())
    assert len(key["faults"]) == 5 and all(f["evidence_tags"] for f in key["faults"])
    assert key["upstream"]["scenario"] == "demo"


def test_upstream_cut_and_faults_visible(demo_run):
    wide = pd.read_parquet(demo_run[0] / "historian_60s.parquet")
    day = lambda a, b: wide.iloc[int(a * 1440):int(b * 1440)]
    base = day(6.9, 8.4)
    assert day(14.7, 15.1)["FI-101"].mean() < 0.96 * base["FI-101"].mean()          # ammonia plant makeup cut
    assert day(10.0, 11.0)["FI-501"].mean() > base["FI-501"].mean() + 5               # stripper efficiency loss
    assert day(20.0, 22.0)["PI-401"].mean() < base["PI-401"].mean() - 0.3              # condenser fouling
    assert day(23.7, 24.3)["FI-103"].mean() > base["FI-103"].mean() + 1                # compressor capacity
    assert day(26.5, 28.5)["AI-702"].mean() > base["AI-702"].mean() + 0.4              # biuret
