import pandas as pd
import pytest

from plantsim import streams
from plantsim.historian import Historian


def test_streams_written_under_key_once_per_minute(toy_run):
    assert not (toy_run / streams.FILE).exists()
    df = pd.read_parquet(toy_run / "key" / streams.FILE)
    assert len(df) == 6 * 60 and list(df.columns) == ["timestamp", "outflow_t_h"]
    assert (df.timestamp.diff().dropna() == pd.Timedelta(minutes=1)).all()
    assert df.outflow_t_h.between(20, 60).all()


def test_read_checks_start_and_length(toy_run):
    start = pd.Timestamp("2025-06-01", tz="UTC")
    assert len(streams.read(toy_run, start, 0.25)) == 360
    assert len(streams.read(toy_run, start, 0.1)) == 360          # shorter downstream run is fine
    with pytest.raises(ValueError, match="covers"):
        streams.read(toy_run, start, 0.5)
    with pytest.raises(ValueError, match="covers"):
        streams.read(toy_run, start + pd.Timedelta(hours=1), 0.1)
    with pytest.raises(ValueError, match="no key/"):
        streams.read(toy_run.parent, start, 0.1)


def test_streams_not_in_live_store(toy_db):
    h = Historian(toy_db)
    assert "outflow_t_h" not in set(h.tags().tag)
    assert b"outflow_t_h" not in toy_db.read_bytes()


def _downstream(tmp_path, toy_run, **extra):
    """A copy of the toy unit whose make_plant records the streams it is given, and a scenario naming toy_run."""
    import dataclasses
    import os
    import yaml
    from toyunit import UNIT, Plant
    seen = {}

    def make_plant(seed, start_hour_local, streams=None):
        seen["streams"] = streams
        return Plant(seed=seed, start_hour_local=start_hour_local)

    sc = dict(name="down", start="2025-06-01T00:00:00Z", days=0.1, seed=1, **extra)
    sc.setdefault("upstream", os.path.relpath(toy_run, tmp_path))   # relative to the scenario file
    path = tmp_path / "down.yaml"
    path.write_text(yaml.safe_dump(sc))
    return dataclasses.replace(UNIT, make_plant=make_plant), path, seen


def test_downstream_plant_gets_upstream_streams(toy_run, tmp_path):
    import hashlib
    from plantsim.scenario import Scenario, run
    unit, path, seen = _downstream(tmp_path, toy_run)
    _, _, key = run(unit, Scenario.load(path, unit.faults))
    assert list(seen["streams"].columns) == ["timestamp", "outflow_t_h"] and len(seen["streams"]) == 360
    assert key["upstream"] == {"scenario": "toy", "seed": 3, "streams_sha256": hashlib.sha256(
        (toy_run / "key" / streams.FILE).read_bytes()).hexdigest()}


def test_upstream_that_does_not_cover_the_scenario_is_rejected(toy_run, tmp_path):
    from plantsim.scenario import Scenario, run
    unit, path, _ = _downstream(tmp_path, toy_run)
    path.write_text(path.read_text().replace("days: 0.1", "days: 0.5"))
    with pytest.raises(ValueError, match="covers"):
        run(unit, Scenario.load(path, unit.faults))


def test_no_upstream_means_no_streams_and_no_key_entry(tmp_path):
    from plantsim.scenario import Scenario, run
    from toyunit import UNIT
    path = tmp_path / "plain.yaml"
    path.write_text("name: plain\nstart: 2025-06-01T00:00:00Z\ndays: 0.01\n")
    _, _, key = run(UNIT, Scenario.load(path, UNIT.faults))
    assert "upstream" not in key
