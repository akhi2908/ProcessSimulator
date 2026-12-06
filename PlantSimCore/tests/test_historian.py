"""Batch outputs, replay store and the read-only Historian client, on the toy unit."""
import json
import sqlite3

import pandas as pd
import pytest

from plantsim.historian import Historian
from toyunit import NAMES


def test_generate_outputs(toy_run):
    for f in ("historian.parquet", "historian_60s.parquet", "tags.csv", "PROCESS_DESCRIPTION.md"):
        assert (toy_run / f).exists(), f
    key = json.loads((toy_run / "key" / "answer_key.json").read_text())
    assert key["artifacts"]["outages"] and key["artifacts"]["stuck"] and key["artifacts"]["spikes"]
    long = pd.read_parquet(toy_run / "historian.parquet")
    assert set(long.tag) == set(NAMES)
    assert (long.quality == 2).any()                     # the outage is marked bad
    assert len(long) < 0.5 * len(NAMES) * 0.25 * 8640    # compressed
    wide = pd.read_parquet(toy_run / "historian_60s.parquet")
    assert len(wide) == 6 * 60 and wide["FI-2"].isna().any() and not wide["FI-1"].isna().any()


def test_status_tags_stored_on_change(toy_run):
    long = pd.read_parquet(toy_run / "historian.parquet")
    sp = long[(long.tag == "LIC-1.SP") & (long.quality == 0)]
    assert list(sp.value.round(3).drop_duplicates()) == [50.0, 55.0]


def test_stuck_reading_stores_no_points(toy_run):
    long = pd.read_parquet(toy_run / "historian.parquet")
    s = long[long.tag == "TI-1"].timestamp
    t0 = pd.Timestamp("2025-06-01", tz="UTC") + pd.Timedelta(days=0.12)
    assert ((s > t0 + pd.Timedelta(minutes=5)) & (s < t0 + pd.Timedelta(minutes=55))).sum() == 0


def test_query_never_returns_future(toy_db):
    con = sqlite3.connect(toy_db)
    start, end = (int(con.execute(f"SELECT value FROM meta WHERE key='{k}'").fetchone()[0]) for k in ("start", "end"))
    mid = (start + end) // 2
    con.execute("UPDATE meta SET value=? WHERE key='now'", (str(mid),))
    con.commit()
    try:
        h = Historian(toy_db)
        assert h.now() == pd.Timestamp(mid, unit="ms", tz="UTC")
        for tag in ("FI-1", "LIC-1.SP", "AI-1"):
            df = h.query(tag)
            assert len(df) and df.timestamp.max() <= h.now()
            assert h.query(tag, end=pd.Timestamp(end, unit="ms", tz="UTC")).timestamp.max() <= h.now()
        assert (h.latest().timestamp <= h.now()).all()
    finally:
        con.execute("UPDATE meta SET value=? WHERE key='now'", (str(end),))
        con.commit()


def test_events_and_resample(toy_db):
    h = Historian(toy_db)
    ev = h.events()
    # one operator entry; the NODE-A status tags are not re-stored by the NODE-B outage
    assert len(ev) == 1 and ev.tag.iloc[0] == "LIC-1.SP" and ev.value.iloc[0] == pytest.approx(55.0)
    r = h.query("FI-1", resample="10min")
    assert len(r) > 30 and r.value.notna().mean() > 0.9


def test_client_is_read_only_and_has_no_answer_key(toy_db, toy_run):
    h = Historian(toy_db)
    with pytest.raises(sqlite3.OperationalError):
        h.con.execute("DELETE FROM points")
    tables = {r[0] for r in h.con.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    assert tables == {"points", "meta", "tags", "snapshot", "journal"}   # the last two are empty after a replay
    assert "root_cause" not in toy_db.read_bytes().decode("latin-1")
    assert "answer_key" not in open(__import__("plantsim.historian", fromlist=["x"]).__file__).read()
    assert (toy_run / "key" / "answer_key.json").read_text()   # the key exists, but only in key/



def test_replay_over_stale_store_held_open_by_a_viewer(toy_run, tmp_path):
    # Real failure: a streaming replay was stopped (its -wal and -shm left behind) while a viewer process kept the
    # store open; replaying to the same path then raised "disk I/O error" because only live.sqlite was deleted.
    import subprocess
    import sys
    import time
    from plantsim.historian import replay
    db = tmp_path / "live.sqlite"
    subprocess.run([sys.executable, "-c", f"""
import os, sqlite3
c = sqlite3.connect({str(db)!r}); c.execute('PRAGMA journal_mode=WAL'); c.execute('PRAGMA wal_autocheckpoint=0')
c.execute('CREATE TABLE points(tag, ts, value, quality)')
for k in range(300):
    c.executemany('INSERT INTO points VALUES (?,?,?,?)', [('T', k * 1000 + i, 1.0, 0) for i in range(1000)]); c.commit()
os._exit(0)"""], check=True)
    viewer = subprocess.Popen([sys.executable, "-c", f"""
import sqlite3, time
c = sqlite3.connect('file:{db}?mode=ro', uri=True); c.execute('SELECT count(*) FROM points').fetchone()
print('ready', flush=True)
while True:
    time.sleep(0.2); c.execute('SELECT count(*) FROM points').fetchone()"""], stdout=subprocess.PIPE, text=True)
    try:
        assert viewer.stdout.readline().strip() == "ready"
        time.sleep(0.3)
        replay(toy_run, db, speed=0, log=lambda *_: None)
        assert len(Historian(db).latest()) == len(NAMES)
    finally:
        viewer.kill()
