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


@njit(cache=False)
def _stream_block(v, b, i0, e, status, a, va, up, lo, vprev, vpp, bprev, bpp, kept, start):
    """One block of rows (global indices i0..i0+n-1) through swinging door (or change detection for status tags) and
    the outage rules of compress(). Decisions lag one row: row j decides global row i0+j-1 (kept, start = BAD
    marker). State arrays (one entry per tag) are updated in place."""
    n, m = v.shape
    for j in range(n):
        i = i0 + j
        for c in range(m):
            x = v[j, c]
            if i == 0:
                a[c], va[c], up[c], lo[c] = 0, x, np.inf, -np.inf
            else:
                if status[c]:
                    door = i - 1 == 0 or vprev[c] != vpp[c]
                else:
                    door = i - 1 == 0
                    dtt = i - a[c]
                    up[c] = min(up[c], (x + e[c] - va[c]) / dtt)
                    lo[c] = max(lo[c], (x - e[c] - va[c]) / dtt)
                    if lo[c] > up[c]:
                        door = True
                        a[c], va[c] = i - 1, vprev[c]
                        up[c] = x + e[c] - va[c]
                        lo[c] = x - e[c] - va[c]
                s = bprev[c] and not bpp[c]
                end = bpp[c] and not bprev[c]
                kept[j, c] = s or end or (door and not bprev[c])
                start[j, c] = s
            vpp[c], vprev[c] = vprev[c], x
            bpp[c], bprev[c] = bprev[c], b[j, c]


class StreamCompressor:
    """compress() for data that arrives in blocks (live mode): the same points, except that a row is decided one
    row late and the batch run's forced last point is not stored (the live store's snapshot table holds the latest
    value)."""

    def __init__(self, tags):
        m = len(tags)
        self.e = np.array([0.0 if t.cls == "status" else
                           (t.deadband_pct if t.deadband_pct is not None else CLASSES[t.cls]["deadband"]) * t.span / 100
                           for t in tags])
        self.status = np.array([t.cls == "status" for t in tags])
        self.a = np.zeros(m, dtype=np.int64)
        self.va, self.up, self.lo = np.zeros(m), np.full(m, np.inf), np.full(m, -np.inf)
        self.vprev, self.vpp = np.full(m, np.nan), np.full(m, np.nan)
        self.bprev, self.bpp = np.zeros(m, dtype=np.bool_), np.zeros(m, dtype=np.bool_)
        self.i = 0          # global index of the next row

    def push(self, data, bad):
        """data [n x tags] (float32, as in batch), bad [n x tags] outage mask. Returns (row, col, value, quality)
        arrays of the stored points, ordered by row then column; row is the global row index (time = start +
        row * dt)."""
        v = np.asarray(data, dtype=np.float32).astype(np.float64)
        b = np.asarray(bad, dtype=np.bool_)
        kept, start = np.zeros(v.shape, dtype=np.bool_), np.zeros(v.shape, dtype=np.bool_)
        decided = np.vstack([self.vprev[None, :], v[:-1]])      # values of global rows i0-1 .. i0+n-2
        _stream_block(v, b, self.i, self.e, self.status, self.a, self.va, self.up, self.lo, self.vprev, self.vpp,
                      self.bprev, self.bpp, kept, start)
        jj, cc = np.nonzero(kept)                                 # row-major: ordered by row, then column
        s = start[jj, cc]
        rows = self.i + jj - 1
        self.i += len(v)
        return (rows, cc, np.where(s, np.nan, decided[jj, cc]).astype(np.float32),
                np.where(s, BAD, GOOD).astype(np.int8))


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
                                 range_hi REAL, role TEXT, loop TEXT, dcs_node TEXT, instrument_class TEXT);
CREATE TABLE IF NOT EXISTS snapshot (tag TEXT PRIMARY KEY, ts INTEGER NOT NULL, value REAL, quality INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS journal (ts INTEGER NOT NULL, tag TEXT NOT NULL, previous REAL, value REAL,
                                    user TEXT NOT NULL, note TEXT);
"""
TAG_COLUMNS = ["tag", "description", "units", "range_lo", "range_hi", "role", "loop", "dcs_node", "instrument_class"]


def _ms(ts):
    return int(pd.Timestamp(ts).as_unit("ns").value // 1_000_000)


def replay(run_dir, db_path, speed=600.0, tick=0.5, log=print):
    """Stream a batch run's historian.parquet into a SQLite store as simulated time advances.
    speed = simulated seconds per wall second; speed <= 0 loads everything at once."""
    replay_site([("", run_dir)], db_path, speed, tick, log)


def prefix_tags(tags, prefix):
    """A tag table (tags.csv layout) with every tag, loop and DCS node name prefixed ("UREA:FI-101"); empty loops
    stay empty."""
    tags = tags.copy()
    if prefix:
        p = lambda s: s.where(s.isna() | (s == ""), prefix + ":" + s.astype(str))
        tags["tag"], tags["loop"], tags["dcs_node"] = prefix + ":" + tags.tag, p(tags.loop), p(tags.dcs_node)
    return tags


def _prefixed(run_dir, prefix):
    """A run's points and tag table, with every tag, loop and DCS node name prefixed ("UREA:FI-101")."""
    long = pd.read_parquet(Path(run_dir) / "historian.parquet")
    tags = prefix_tags(pd.read_csv(Path(run_dir) / "tags.csv"), prefix)
    if prefix:
        long["tag"] = prefix + ":" + long.tag.astype(str)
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
    con.executemany(f"INSERT INTO tags ({','.join(TAG_COLUMNS)}) VALUES ({','.join('?' * len(TAG_COLUMNS))})",
                    tags[TAG_COLUMNS].fillna("").itertuples(index=False, name=None))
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

    def phase(self):
        """A live store's phase: 'backfill', 'catchup' or 'live' (ADR 0008). None for a replay store."""
        r = self.con.execute("SELECT value FROM meta WHERE key='phase'").fetchone()
        return r[0] if r else None

    def _snapshot(self, tag=None):
        """Latest values not yet archived (live stores only; a replay store has none)."""
        now = self._meta("now")
        q = "SELECT tag, ts, value, quality FROM snapshot WHERE ts<=?" + (" AND tag=?" if tag else "")
        return pd.read_sql(q, self.con, params=(now, tag) if tag else (now,))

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
        snap = self._snapshot(tag)          # live store: the latest value, not archived yet
        snap = snap[(snap.ts >= s) & (snap.ts <= e) & (snap.ts > (df.ts.max() if len(df) else -1))]
        if len(snap):
            df = pd.concat([df, snap[["ts", "value", "quality"]]], ignore_index=True)
        df["timestamp"] = pd.to_datetime(df.pop("ts"), unit="ms", utc=True)
        df = df[["timestamp", "value", "quality"]]
        if resample:
            g = df[df.quality == GOOD].set_index("timestamp").value.resample(resample).mean()
            df = g.reset_index()
        return df

    def before(self, tag, t):
        """The last stored point of one tag strictly before t (0 or 1 rows): where a line enters a window, as
        compression keeps a point only when the value changes."""
        df = pd.read_sql("SELECT ts, value, quality FROM points WHERE tag=? AND ts<? ORDER BY ts DESC LIMIT 1",
                         self.con, params=(tag, min(_ms(t), self._meta("now"))))
        df.insert(0, "timestamp", pd.to_datetime(df.pop("ts"), unit="ms", utc=True))
        return df

    def latest(self):
        """Most recent value of every tag (from the snapshot in a live store)."""
        now = self._meta("now")
        snap = self._snapshot()
        if len(snap):
            return snap.assign(timestamp=lambda d: pd.to_datetime(d.ts, unit="ms", utc=True)).drop(columns="ts")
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

    def journal(self, start=None, end=None):
        """Operator entries with who made them (live stores): timestamp, tag, previous, value, user, note."""
        now = self._meta("now")
        s = _ms(start) if start is not None else 0
        e = min(_ms(end), now) if end is not None else now
        df = pd.read_sql("SELECT ts, tag, previous, value, user, note FROM journal WHERE ts>=? AND ts<=? ORDER BY ts",
                         self.con, params=(s, e))
        df.insert(0, "timestamp", pd.to_datetime(df.pop("ts"), unit="ms", utc=True))
        return df
