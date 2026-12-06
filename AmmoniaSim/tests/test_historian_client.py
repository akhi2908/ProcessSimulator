import sqlite3

import pandas as pd
import pytest

from plantsim.historian import Historian


def test_query_never_returns_future(short_db):
    con = sqlite3.connect(short_db)
    start, end = (int(con.execute(f"SELECT value FROM meta WHERE key='{k}'").fetchone()[0]) for k in ("start", "end"))
    mid = (start + end) // 2
    con.execute("UPDATE meta SET value=? WHERE key='now'", (str(mid),))
    con.commit()
    h = Historian(short_db)
    assert h.now() == pd.Timestamp(mid, unit="ms", tz="UTC")
    for tag in ("PI-501", "TIC-302.SP", "AI-301"):
        df = h.query(tag)
        assert len(df) and df.timestamp.max() <= h.now()
        assert h.query(tag, end=pd.Timestamp(end, unit="ms", tz="UTC")).timestamp.max() <= h.now()
    assert (h.latest().timestamp <= h.now()).all()
    con.execute("UPDATE meta SET value=? WHERE key='now'", (str(end),))
    con.commit()


def test_events_and_resample(short_db):
    h = Historian(short_db)
    ev = h.events()
    row = ev[ev.tag == "TIC-302.SP"]
    assert len(row) == 1 and row.value.iloc[0] == pytest.approx(423.0)
    # the NODE-B outage re-stores status tags when it ends; those are not operator entries
    assert (ev.value != ev.previous).all() and len(ev) == 1
    r = h.query("PI-501", resample="10min")
    assert len(r) > 30 and r.value.notna().mean() > 0.9


def test_client_is_read_only_and_has_no_answer_key(short_db, short_run):
    h = Historian(short_db)
    with pytest.raises(sqlite3.OperationalError):
        h.con.execute("DELETE FROM points")
    tables = {r[0] for r in h.con.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    assert tables == {"points", "meta", "tags", "snapshot", "journal"}   # the last two are empty after a replay
    key_text = (short_run / "key" / "answer_key.json").read_text()
    assert "root_cause" not in short_db.read_bytes().decode("latin-1")
    assert "answer_key" not in open(__import__("plantsim.historian", fromlist=["x"]).__file__).read()
    assert key_text   # the key exists, but only in the run's key/ folder
