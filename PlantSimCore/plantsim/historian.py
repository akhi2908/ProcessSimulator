"""Historian layer: data artifacts, swinging-door compression, parquet and SQLite writers, and the
read-only Historian client that agents and the viewer use."""
import json
import sqlite3
import time
from pathlib import Path

import numpy as np
import pandas as pd
from numba import njit

from .instruments import CLASSES

GOOD, UNCERTAIN, BAD = 0, 1, 2


# ---------------------------------------------------------------- artifacts
def apply_artifacts(meas, times, sc, rng, tags):
    """Stuck readings and single-sample spikes are written into the data (good quality).
    Returns (data, bad_mask, spike_list). bad_mask marks DCS node communication outages."""
    data = meas.copy()
    bad = np.zeros(data.shape, dtype=bool)
    dt = (times[1] - times[0]).total_seconds()
    idx = lambda day: int(round(day * 86400 / dt))
    for s in sc.stuck:
        j, a = [t.name for t in tags].index(s["tag"]), idx(s["day"])
        data[a:a + int(s["minutes"] * 60 / dt), j] = data[a, j]
    for o in sc.outages:
        cols = [j for j, t in enumerate(tags) if t.node == o["node"]]
        a = idx(o["day"])
        bad[a:a + int(o["minutes"] * 60 / dt), cols] = True
    spikes = []
    analog = [j for j, t in enumerate(tags) if t.role in ("PV", "IND") and t.cls not in ("analyzer", "lab", "status")]
    n_spikes = rng.poisson(sc.spikes_per_day * sc.days)
    for _ in range(n_spikes):
        k, j = rng.integers(1, len(data) - 1), analog[rng.integers(len(analog))]
        t = tags[j]
        data[k, j] = np.clip(data[k, j] + rng.choice([-1, 1]) * rng.uniform(0.05, 0.15) * t.span, t.lo, t.hi)
        spikes.append(dict(tag=t.name, time_utc=times[k].strftime("%Y-%m-%dT%H:%M:%SZ")))
    return data, bad, spikes


# ---------------------------------------------------------------- compression
@njit(cache=False)
def _swinging_door(v, e):
    """Indices of points kept by swinging-door compression with deadband e (engineering units)."""
    n = len(v)
    keep = np.zeros(n, dtype=np.bool_)
    keep[0] = True
    keep[n - 1] = True
    a = 0
    up, lo = np.inf, -np.inf
    for i in range(1, n):
        dtt = i - a
        up = min(up, (v[i] + e - v[a]) / dtt)
        lo = max(lo, (v[i] - e - v[a]) / dtt)
        if lo > up:                    # door closed: archive the previous point and restart from it
            keep[i - 1] = True
            a = i - 1
            up = v[i] + e - v[a]
            lo = v[i] - e - v[a]
    return keep


def compress(data, bad, times, tags):
    """Long-format historian table: tag, timestamp, value (float32), quality (int8)."""
    frames = []
    for j, t in enumerate(tags):
        v = data[:, j].astype(np.float64)
        b = bad[:, j]
        if t.cls == "status":
            keep = np.r_[True, np.diff(v) != 0]
        else:
            db = (t.deadband_pct if t.deadband_pct is not None else CLASSES[t.cls]["deadband"]) * t.span / 100
            keep = _swinging_door(v, db)
        # outages: one BAD point at the start of each outage, and a forced good point when it ends
        edges = np.diff(np.r_[False, b, False].astype(int))
        starts, ends = np.where(edges == 1)[0], np.where(edges == -1)[0]
        keep &= ~b
        keep[ends[ends < len(v)]] = True
        q = np.zeros(len(v), dtype=np.int8)
        q[starts] = BAD
        keep[starts] = True
        sel = np.where(keep)[0]
        frames.append(pd.DataFrame({"tag": t.name, "timestamp": times[sel],
                                    "value": np.where(q[sel] == BAD, np.nan, v[sel]).astype(np.float32),
                                    "quality": q[sel]}))
    df = pd.concat(frames, ignore_index=True)
    return df.sort_values(["timestamp", "tag"], kind="stable").reset_index(drop=True)


def _ns(ts):
    """Timestamps as int64 nanoseconds, whatever unit pandas stored them in."""
    return ts.dt.as_unit("ns").astype("int64").to_numpy()


def grid(long, start, end, tags, freq="60s"):
    """Regular grid, one column per tag: linear interpolation of good points (status tags: hold).
    Grid points inside a node outage are NaN."""
    idx = pd.date_range(start, end, freq=freq, inclusive="left").as_unit("ns")
    x = idx.asi8
    by_name = {t.name: t for t in tags}
    out = {}
    for name, g in long.groupby("tag", sort=False):
        good = g[g.quality == GOOD]
        tx, tv = _ns(good.timestamp), good.value.to_numpy(dtype=np.float64)
        if by_name[name].cls == "status":
            pos = np.searchsorted(tx, x, side="right") - 1
            col = np.where(pos >= 0, tv[np.clip(pos, 0, None)], np.nan)
        else:
            col = np.interp(x, tx, tv)
        badt = _ns(g[g.quality == BAD].timestamp)
        for b in badt:   # NaN from the BAD marker until the next good point
            nxt = tx[tx > b]
            col[(x >= b) & (x < (nxt[0] if len(nxt) else x[-1] + 1))] = np.nan
        out[name] = col.astype(np.float32)
    w = pd.DataFrame(out, index=idx)[[t.name for t in tags]]
    w.index.name = "timestamp"
    return w.reset_index()


def tags_table(tags):
    return pd.DataFrame([dict(tag=t.name, description=t.desc, units=t.units, range_lo=t.lo, range_hi=t.hi,
                              instrument_class=t.cls, role=t.role, loop=t.loop, dcs_node=t.node,
                              transport_lag_s=t.delay_s,
                              compression_deadband_pct=(t.deadband_pct if t.deadband_pct is not None
                                                        else CLASSES[t.cls]["deadband"]),
                              sensor_lag_s=CLASSES[t.cls]["lag"], update_period_s=CLASSES[t.cls]["update"] or 10.0)
                         for t in tags])


# ---------------------------------------------------------------- live store (SQLite, WAL)
SCHEMA = """
CREATE TABLE IF NOT EXISTS points (tag TEXT NOT NULL, ts INTEGER NOT NULL, value REAL, quality INTEGER NOT NULL);
CREATE INDEX IF NOT EXISTS points_tag_ts ON points (tag, ts);
CREATE TABLE IF NOT EXISTS meta (key TEXT PRIMARY KEY, value TEXT);
CREATE TABLE IF NOT EXISTS tags (tag TEXT PRIMARY KEY, description TEXT, units TEXT, range_lo REAL,
                                 range_hi REAL, role TEXT, loop TEXT, dcs_node TEXT);
"""


def _ms(ts):
    return int(pd.Timestamp(ts).as_unit("ns").value // 1_000_000)


def replay(run_dir, db_path, speed=600.0, tick=0.5, log=print):
    """Stream a batch run's historian.parquet into a SQLite store as simulated time advances.
    speed = simulated seconds per wall second; speed <= 0 loads everything at once."""
    replay_site([("", run_dir)], db_path, speed, tick, log)


def _prefixed(run_dir, prefix):
    """A run's points and tag table, with every tag, loop and DCS node name prefixed ("UREA:FI-101")."""
    long = pd.read_parquet(Path(run_dir) / "historian.parquet")
    tags = pd.read_csv(Path(run_dir) / "tags.csv")
    if prefix:
        p = lambda s: s.where(s.isna(), prefix + ":" + s.astype(str))
        long["tag"] = prefix + ":" + long.tag.astype(str)
        tags["tag"], tags["loop"], tags["dcs_node"] = prefix + ":" + tags.tag, p(tags.loop), p(tags.dcs_node)
    return long, tags


def replay_site(runs, db_path, speed=600.0, tick=0.5, log=print, site=None):
    """Stream several runs into one SQLite store (a site historian, ADR 0006). runs: [(prefix, run folder)]; an empty
    prefix keeps the tag names. site: the site record kept in the store's meta table (Historian.site())."""
    db_path = Path(db_path)
    parts = [_prefixed(r, p) for p, r in runs]
    long = pd.concat([lg for lg, _ in parts], ignore_index=True).sort_values(["timestamp", "tag"], kind="stable")
    tags = pd.concat([t for _, t in parts], ignore_index=True)
    # Remove the WAL side files too: stale ones from a stopped replay, still held open by a viewer, break the new store.
    for p in (db_path, db_path.with_name(db_path.name + "-wal"), db_path.with_name(db_path.name + "-shm")):
        p.unlink(missing_ok=True)
    con = sqlite3.connect(db_path)
    con.execute("PRAGMA journal_mode=WAL")
    con.executescript(SCHEMA)
    con.executemany("INSERT INTO tags VALUES (?,?,?,?,?,?,?,?)",
                    tags[["tag", "description", "units", "range_lo", "range_hi", "role", "loop", "dcs_node"]]
                    .fillna("").itertuples(index=False, name=None))
    ts = _ns(long.timestamp) // 1_000_000
    rows = list(zip(long.tag.astype(str), ts.tolist(), long.value.astype(float).where(long.value.notna(), None),
                    long.quality.astype(int).tolist()))
    t0, t_end = int(ts.min()), int(ts.max())
    con.executemany("INSERT OR REPLACE INTO meta VALUES (?,?)",
                    [("start", str(t0)), ("end", str(t_end)), ("now", str(t0))]
                    + ([("site", json.dumps(site))] if site else []))
    con.commit()
    i, wall0 = 0, time.monotonic()
    while True:
        now = t_end if speed <= 0 else min(t_end, t0 + int((time.monotonic() - wall0) * speed * 1000))
        j = int(np.searchsorted(ts, now, side="right"))
        if j > i:
            con.executemany("INSERT INTO points VALUES (?,?,?,?)", rows[i:j])
            i = j
        con.execute("INSERT OR REPLACE INTO meta VALUES ('now', ?)", (str(now),))
        con.commit()
        if now >= t_end:
            break
        time.sleep(tick)
    con.close()
    log(f"replay finished: {i} points")


class Historian:
    """Read-only client for the live store. Every read is capped at now(); there is no access to the
    answer key (it is never written to the store)."""

    def __init__(self, db_path):
        self.con = sqlite3.connect(f"file:{Path(db_path).resolve()}?mode=ro", uri=True, check_same_thread=False)

    def _meta(self, key):
        r = self.con.execute("SELECT value FROM meta WHERE key=?", (key,)).fetchone()
        return int(r[0]) if r else None

    def now(self):
        return pd.Timestamp(self._meta("now"), unit="ms", tz="UTC")

    def start(self):
        return pd.Timestamp(self._meta("start"), unit="ms", tz="UTC")

    def tags(self):
        return pd.read_sql("SELECT * FROM tags", self.con)

    def site(self):
        """For a site store: {name, units: [{prefix, title, app, description}]}. None for a single unit's store."""
        r = self.con.execute("SELECT value FROM meta WHERE key='site'").fetchone()
        return json.loads(r[0]) if r else None

    def query(self, tag, start=None, end=None, resample=None):
        """Stored points for one tag between start and end (both capped at now). With resample
        (e.g. '1min'), returns the mean of good values per interval."""
        now = self._meta("now")
        s = _ms(start) if start is not None else 0
        e = min(_ms(end), now) if end is not None else now
        df = pd.read_sql("SELECT ts, value, quality FROM points WHERE tag=? AND ts>=? AND ts<=? ORDER BY ts",
                         self.con, params=(tag, s, e))
        df["timestamp"] = pd.to_datetime(df.pop("ts"), unit="ms", utc=True)
        df = df[["timestamp", "value", "quality"]]
        if resample:
            g = df[df.quality == GOOD].set_index("timestamp").value.resample(resample).mean()
            df = g.reset_index()
        return df

    def latest(self):
        """Most recent stored value of every tag."""
        now = self._meta("now")
        return pd.read_sql("SELECT p.tag, p.ts, p.value, p.quality FROM points p JOIN "
                           "(SELECT tag, MAX(ts) AS ts FROM points WHERE ts<=? GROUP BY tag) m "
                           "ON p.tag=m.tag AND p.ts=m.ts", self.con, params=(now,)).assign(
            timestamp=lambda d: pd.to_datetime(d.ts, unit="ms", utc=True)).drop(columns="ts")

    def events(self, start=None, end=None):
        """Setpoint and mode changes (operator entries), from the SP/MODE tags."""
        now = self._meta("now")
        s = _ms(start) if start is not None else 0
        e = min(_ms(end), now) if end is not None else now
        status = [r[0] for r in self.con.execute("SELECT tag FROM tags WHERE role IN ('SP','MODE')")]
        marks = ",".join("?" * len(status))
        df = pd.read_sql(f"SELECT tag, ts, value FROM points WHERE tag IN ({marks}) AND ts<=? AND quality=0 "
                         "ORDER BY tag, ts", self.con, params=(*status, e))   # uses the (tag, ts) index
        df["previous"] = df.groupby("tag").value.shift()
        df = df[df.previous.notna() & (df.value != df.previous) & (df.ts >= s)]   # skip re-stored, unchanged points
        df["timestamp"] = pd.to_datetime(df.pop("ts"), unit="ms", utc=True)
        return df[["timestamp", "tag", "previous", "value"]].sort_values("timestamp").reset_index(drop=True)
