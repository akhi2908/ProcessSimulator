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
