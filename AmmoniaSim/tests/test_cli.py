import json

import pandas as pd

from ammsim.cli import main
from ammsim.tags import NAMES


def test_generate_outputs(short_run):
    for f in ("historian.parquet", "historian_60s.parquet", "tags.csv", "PROCESS_DESCRIPTION.md"):
        assert (short_run / f).exists(), f
    key = json.loads((short_run / "key" / "answer_key.json").read_text())
    assert key["artifacts"]["outages"] and key["artifacts"]["stuck"] and key["artifacts"]["spikes"]
    long = pd.read_parquet(short_run / "historian.parquet")
    assert set(long.tag) == set(NAMES)
    assert (long.quality == 2).any()                     # the outage is marked bad
    wide = pd.read_parquet(short_run / "historian_60s.parquet")
    assert len(wide) == 6 * 60 and wide["PI-501"].isna().any()


def test_stuck_reading_stores_no_points(short_run):
    long = pd.read_parquet(short_run / "historian.parquet")
    s = long[long.tag == "TI-322"].timestamp
    t0 = pd.Timestamp("2025-06-01", tz="UTC") + pd.Timedelta(hours=1.2)
    assert ((s > t0 + pd.Timedelta(minutes=5)) & (s < t0 + pd.Timedelta(minutes=55))).sum() == 0


def test_replay_and_describe(short_db, tmp_path):
    assert short_db.exists()
    out = tmp_path / "PD.md"
    main(["describe", "--out", str(out)])
    assert out.read_text().startswith("# Ammonia synthesis loop")
