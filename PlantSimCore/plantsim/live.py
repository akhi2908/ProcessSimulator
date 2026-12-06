"""Live mode (ADR 0008, 0009): every unit of a site stepped in one process, indefinitely, writing as it goes.

One loop, three phases: a backfill as fast as possible from `backfill_days` before the start moment, a catch-up to
the wall clock, then real time. Events (faults, distractor actions, artifacts) come from plantsim.faultgen; setpoint
commands from an inbox; points go through a StreamCompressor to a writer. State is checkpointed so a restart resumes
with no gap and no duplicate.

live.yaml (paths relative to the file):
    name: Ammonia-urea site
    seed: 7
    utc_offset_hours: 3
    backfill_days: 182.5          # history before the start moment (default 182.5)
    generator: {}                 # overrides of plantsim.faultgen.DEFAULTS for every unit
    units:
      - {prefix: AMM, unit: ammsim.unit:UNIT, app: ../../AmmoniaSim/app}
      - {prefix: UREA, unit: ureasim.unit:UNIT, app: ../app, upstream: AMM}
    # per unit, optional: title, seed (plant seed), generator: {...}, script: {faults, actions, outages, stuck}

Output folder:
    site.sqlite        the store (Historian client, viewers)            consumers read this
    commands.sqlite    setpoint inbox (submit(), `plantsim set`)         consumers may write this
    key/answer_key.json  grows as events happen                         hidden, like a batch run's key/
    state/checkpoint.pkl plant and generator state                      hidden (it reveals the faults)
    state/code.json    fingerprint of the simulator code the run started with (a resume with other code is refused)
    state/last_values.json  every tag's value at the last checkpoint, readable by any code version (for --upgrade)

upgrade=True (`plantsim live --upgrade`, ADR 0011) continues an existing run with new code or a new site file: the
history up to the last checkpoint is kept, the plants restart from normal operation there, and the key carries on.
"""
import ast
import hashlib
import importlib
import json
import math
import os
import pickle
import re
import sqlite3
import time
from pathlib import Path

import numpy as np
import pandas as pd
import yaml

from . import historian as H
from .faultgen import Generator
from .scenario import _shape

BLOCK = 360                      # scans per block in the fast phases (1 h at a 10 s scan)
CHECKPOINT_SIM_S = 600           # checkpoint at most every 10 simulated minutes ...
CHECKPOINT_WALL_S = 10           # ... and every 10 wall seconds
CATCHUP_S = 60                   # more than this behind the wall clock: phase 'catchup'
DISTRACTOR_USER = "operator"     # the journal's user for the generator's operator actions
UPGRADE_TAG, UPGRADE_USER = "SITE", "system"   # the journal entry marking an upgrade


# ---------------------------------------------------------------- config
def load_config(path):
    """The site's live configuration with units imported. Raises ValueError for a bad file."""
    path = Path(path)
    text = path.read_text()
    d = yaml.safe_load(text)
    units, seen = [], []
    for i, u in enumerate(d["units"]):
        if not re.fullmatch(r"[A-Z0-9]+", u["prefix"]):
            raise ValueError(f"prefix {u['prefix']!r}: use capital letters and digits")
        if u["prefix"] in seen:
            raise ValueError(f"unit prefixes must be unique: {u['prefix']}")
        if u.get("upstream") and u["upstream"] not in seen:
            raise ValueError(f"{u['prefix']}: upstream {u['upstream']!r} must be listed before it")
        module, attr = u["unit"].split(":")
        unit = getattr(importlib.import_module(module), attr)
        seed = u.get("seed", int(np.random.SeedSequence([d.get("seed", 0), i]).generate_state(1)[0]))
        units.append(dict(prefix=u["prefix"], unit=unit, module=module, title=u.get("title", unit.title), seed=seed,
                          gen_seed=np.random.SeedSequence([d.get("seed", 0), i, 1]),
                          app=str((path.parent / u["app"]).resolve()) if u.get("app") else None,
                          upstream=u.get("upstream"), generator={**d.get("generator", {}), **u.get("generator", {})},
                          script=u.get("script", {})))
        seen.append(u["prefix"])
    return dict(name=d["name"], seed=d.get("seed", 0), utc_offset_hours=d.get("utc_offset_hours", 0.0),
                backfill_days=d.get("backfill_days", 182.5), units=units,
                sha256=hashlib.sha256(text.encode()).hexdigest())


def code_fingerprint(modules):
    """{package: sha256} of the simulator code: plantsim and the top-level package of each unit module (a plain
    module: its file). Comments, docstrings and layout are ignored, so only a change to the code itself counts."""
    out = {}
    for name in sorted({"plantsim", *(m.split(".")[0] for m in modules)}):
        mod = importlib.import_module(name)
        files = sorted(Path(mod.__path__[0]).rglob("*.py")) if hasattr(mod, "__path__") else [Path(mod.__file__)]
        h = hashlib.sha256()
        for f in files:
            tree = ast.parse(f.read_text())
            for node in ast.walk(tree):
                body = getattr(node, "body", None)
                if (isinstance(body, list) and body and isinstance(body[0], ast.Expr)
                        and isinstance(body[0].value, ast.Constant) and isinstance(body[0].value.value, str)):
                    node.body = body[1:] or [ast.Pass()]
            h.update(f.name.encode() + ast.dump(tree).encode())
        out[name] = h.hexdigest()
    return out


def _iso(ms):
    return pd.Timestamp(ms, unit="ms", tz="UTC").strftime("%Y-%m-%dT%H:%M:%SZ")


# ---------------------------------------------------------------- writer (ADR 0009)
class SQLiteWriter:
    """The default writer: the SQLite store read by the Historian client and the viewers. Another writer (e.g. into
    a consumer's own database) implements the same four methods; see ADR 0009 and docs/live-mode.md."""

    def __init__(self, db_path):
        self.db = Path(db_path)
        self.con = None

    def open(self, tags, site, start_ms, fresh):
        """tags: DataFrame with historian.TAG_COLUMNS (prefixed names); site: the site record (Historian.site());
        fresh: start an empty store (else continue the existing one: tags new to it are added and the tag
        details and site record updated, so an upgraded site's store describes its current code)."""
        if fresh:
            for p in (self.db, self.db.with_name(self.db.name + "-wal"), self.db.with_name(self.db.name + "-shm")):
                p.unlink(missing_ok=True)
        self.db.parent.mkdir(parents=True, exist_ok=True)
        self.con = sqlite3.connect(self.db)
        self.con.execute("PRAGMA journal_mode=WAL")
        self.con.executescript(H.SCHEMA)
        with self.con:
            self.con.executemany(
                f"INSERT OR REPLACE INTO tags ({','.join(H.TAG_COLUMNS)}) VALUES ({','.join('?' * len(H.TAG_COLUMNS))})",
                tags[H.TAG_COLUMNS].fillna("").itertuples(index=False, name=None))
            self.con.executemany("INSERT OR REPLACE INTO meta VALUES (?,?)", [("mode", "live"), ("site", json.dumps(site))])
            if fresh:
                self.con.executemany("INSERT OR REPLACE INTO meta VALUES (?,?)",
                                     [("start", str(start_ms)), ("end", str(start_ms)), ("now", str(start_ms))])

    def write(self, points, snapshot, journal, now_ms, phase):
        """One transaction. points: [(tag, ts_ms, value or None, quality)] archived points; snapshot: the latest
        value of every tag, same layout; journal: [(ts_ms, tag, previous, value, user, note)]; now_ms: the clock
        (time of the latest scan); phase: 'backfill', 'catchup' or 'live'."""
        with self.con:
            self.con.executemany("INSERT INTO points VALUES (?,?,?,?)", points)
            self.con.executemany("INSERT OR REPLACE INTO snapshot VALUES (?,?,?,?)", snapshot)
            self.con.executemany("INSERT INTO journal VALUES (?,?,?,?,?,?)", journal)
            self.con.executemany("INSERT OR REPLACE INTO meta VALUES (?,?)",
                                 [("now", str(now_ms)), ("end", str(now_ms)), ("phase", phase)])

    def rollback(self, after_ms):
        """Delete everything newer than after_ms (points, snapshot, journal); the engine then rewrites it."""
        with self.con:
            for table in ("points", "snapshot", "journal"):
                self.con.execute(f"DELETE FROM {table} WHERE ts > ?", (after_ms,))
            self.con.executemany("INSERT OR REPLACE INTO meta VALUES (?,?)",
                                 [("now", str(after_ms)), ("end", str(after_ms))])

    def close(self):
        if self.con is not None:
            self.con.close()


# ---------------------------------------------------------------- command inbox
INBOX_SCHEMA = """
CREATE TABLE IF NOT EXISTS commands (id INTEGER PRIMARY KEY AUTOINCREMENT, submitted_at TEXT NOT NULL,
    tag TEXT NOT NULL, value REAL NOT NULL, user TEXT NOT NULL, note TEXT NOT NULL DEFAULT '',
    status TEXT NOT NULL DEFAULT 'pending', handled_ms INTEGER, reason TEXT);
"""


def _inbox_path(where):
    where = Path(where)
    return where / "commands.sqlite" if where.is_dir() else where


def submit(where, tag, value, user, note=""):
    """Queue a setpoint, mode or output change for a running site: tag 'UREA:TIC-701.SP', 'AMM:LIC-501.MODE' (0 MAN,
    1 AUTO), 'AMM:LIC-501.OP' (MAN only). where: the live output folder or its commands.sqlite. Returns the
    command id; it is applied at the next scan once the site is live, or rejected with a reason (commands())."""
    con = sqlite3.connect(_inbox_path(where))
    con.executescript(INBOX_SCHEMA)
    with con:
        cur = con.execute("INSERT INTO commands (submitted_at, tag, value, user, note) VALUES (?,?,?,?,?)",
                          (pd.Timestamp.now(tz="UTC").strftime("%Y-%m-%dT%H:%M:%SZ"), tag, float(value), user, note))
    con.close()
    return cur.lastrowid


def commands(where):
    """Every command with its status ('pending', 'applied', 'rejected'), plant time handled and reason."""
    con = sqlite3.connect(_inbox_path(where))
    con.executescript(INBOX_SCHEMA)
    df = pd.read_sql("SELECT * FROM commands ORDER BY id", con)
    con.close()
    df["handled_at"] = pd.to_datetime(df.pop("handled_ms"), unit="ms", utc=True)
    return df


class SQLiteInbox:
    """The engine's side of the inbox. Another inbox implements pending(), mark() and handled_after()."""

    def __init__(self, path):
        self.con = sqlite3.connect(path)
        self.con.executescript(INBOX_SCHEMA)

    def pending(self):
        """[(id, tag, value, user, note)] in submission order."""
        return self.con.execute("SELECT id, tag, value, user, note FROM commands WHERE status='pending' "
                                "ORDER BY id").fetchall()

    def mark(self, cid, status, handled_ms, reason=None):
        with self.con:
            self.con.execute("UPDATE commands SET status=?, handled_ms=?, reason=? WHERE id=?",
                             (status, handled_ms, reason, cid))

    def handled_after(self, ms):
        """Commands handled after ms: [(id, handled_ms, tag, value, user, note)], to replay after a restart."""
        return self.con.execute("SELECT id, handled_ms, tag, value, user, note FROM commands WHERE status!='pending' "
                                "AND handled_ms > ? ORDER BY handled_ms, id", (ms,)).fetchall()


# ---------------------------------------------------------------- engine
class _Lane:
    """One unit of the running site; everything here is checkpointed."""

    def __init__(self, spec, plant, gen):
        unit = spec["unit"]
        n = len(unit.tags)
        self.prefix, self.upstream = spec["prefix"], spec["upstream"]
        self.plant, self.gen = plant, gen
        self.comp = H.StreamCompressor(unit.tags)
        self.k0 = 0                                        # scan of the compressor's first row (an upgrade's seam)
        self.last = None                                   # latest row (float32, artifacts applied)
        self.last_bad = np.zeros(n, dtype=bool)
        self.bad_until = np.zeros(n, dtype=np.int64)       # outage: bad while k < bad_until
        self.stuck_until = np.zeros(n, dtype=np.int64)
        self.stuck_val = np.zeros(n, dtype=np.float32)
        self.faults = []                                   # faults started and not yet ramped down
        self.rows, self.bads = [], []                      # the block being built
        self.key = dict(faults=[], operator_actions=[], artifacts=dict(outages=[], stuck=[], spikes=[]))


class _State:
    pass


class LiveSite:
    """A site running live. Call run(); stop with the stop callable, `until`, or Ctrl-C / SIGTERM in the CLI.

    writer: default SQLiteWriter(out/site.sqlite); inbox: default SQLiteInbox(out/commands.sqlite); clock() and
    sleep(s) are injectable for tests. A fresh start needs an empty output folder (or fresh=True, which deletes
    its contents); otherwise the site resumes from out/state/checkpoint.pkl."""

    def __init__(self, config, out, writer=None, inbox=None, fresh=False, backfill_days=None, start=None,
                 clock=time.time, sleep=time.sleep, log=print, upgrade=False):
        self.cfg = load_config(config)
        self.units = [u["unit"] for u in self.cfg["units"]]
        self.out = Path(out)
        self.clock, self.sleep, self.log = clock, sleep, log
        self.ckpt = self.out / "state" / "checkpoint.pkl"
        store = self.out / "site.sqlite"
        key_file = self.out / "key" / "answer_key.json"
        if fresh and upgrade:
            raise ValueError("fresh and upgrade exclude each other")
        if upgrade and not key_file.exists():
            raise ValueError(f"{self.out} has no live run to upgrade (no key/answer_key.json)")
        if fresh:
            for p in [self.ckpt, self.out / "key" / "answer_key.json", self.out / "commands.sqlite"]:
                p.unlink(missing_ok=True)
        elif not upgrade and not self.ckpt.exists() and store.exists():
            raise ValueError(f"{self.out} has a store but no checkpoint: start with fresh=True (--fresh) to replace it")
        (self.out / "state").mkdir(parents=True, exist_ok=True)
        (self.out / "key").mkdir(parents=True, exist_ok=True)
        self.writer = writer or SQLiteWriter(store)
        self.inbox = inbox or SQLiteInbox(self.out / "commands.sqlite")
        self.tags = pd.concat([H.prefix_tags(H.tags_table(u["unit"].tags), u["prefix"]) for u in self.cfg["units"]],
                              ignore_index=True)
        site = dict(name=self.cfg["name"], units=[dict(prefix=u["prefix"], title=u["title"], app=u["app"],
                                                       description=u["unit"].describe()) for u in self.cfg["units"]])
        self.code = code_fingerprint([u["module"] for u in self.cfg["units"]])
        code_file = self.out / "state" / "code.json"
        if upgrade:
            self._upgrade(json.loads(key_file.read_text()), site)
            code_file.write_text(json.dumps(self.code, indent=2))
        elif self.ckpt.exists():
            old = json.loads(code_file.read_text()) if code_file.exists() else {}
            changed = sorted(n for n in self.code if old.get(n) != self.code[n])
            if changed:
                raise ValueError(f"the simulator code ({', '.join(changed)}) changed since this run started: go back "
                                 "to that code, or start fresh (--fresh), or continue with this code keeping the history (--upgrade)")
            self.s = pickle.loads(self.ckpt.read_bytes())
            if self.s.sha256 != self.cfg["sha256"]:
                raise ValueError("the site file changed since this run started: restore it, or start fresh")
            self.writer.open(self.tags, site, self.s.start_ms, fresh=False)
            self.writer.rollback(self._t(self.s.k - 2))
            self.replay = {}                                # commands handled after the checkpoint, by scan
            for cid, ms, tag, value, user, note in self.inbox.handled_after(self._t(self.s.k - 1)):
                self.replay.setdefault((ms - self.s.start_ms) // self.s.dt_ms, []).append((cid, tag, value, user, note))
            self.log(f"resumed at {_iso(self._t(self.s.k - 1))}")
        else:
            self.s = self._new_state(backfill_days, start)
            self.writer.open(self.tags, site, self.s.start_ms, fresh=True)
            code_file.write_text(json.dumps(self.code, indent=2))
            self.replay = {}
            self.log(f"fresh start: history from {_iso(self.s.start_ms)}, live from {_iso(self.s.live_ms)}")
        self.names = [[f"{u['prefix']}:{t.name}" for t in u["unit"].tags] for u in self.cfg["units"]]
        self._ckpt_wall, self._ckpt_k = self.clock(), self.s.k

    def _upgrade(self, old, site):
        """Continue the run in the folder with the current code and site file (ADR 0011). The old run's state can't
        be loaded by new code, so the plants restart from normal operation at the old key's end (its last
        checkpoint); the store is cut back to there and the key carries on."""
        start_ms, seam_ms = H._ms(pd.Timestamp(old["start"])), H._ms(pd.Timestamp(old["end"]))
        self.writer.open(self.tags, site, start_ms, fresh=False)
        self.writer.rollback(seam_ms)
        dt_ms = int(round(self.units[0].dt * 1000))
        k0 = (seam_ms - start_ms) // dt_ms + 1
        self.s = self._new_state(None, None, at=(start_ms, k0))
        t0 = _iso(self._t(k0))
        for lane in self.s.lanes:
            key = old["units"].get(lane.prefix)
            if key is None:
                continue
            for f in key["faults"]:
                if f["end_utc"] > t0:                      # cut by the upgrade: the new plants start fault-free
                    f["end_utc"], f["cut_by_upgrade"] = t0, True
            lane.key = key
        self.s.commands = old.get("commands", [])
        values_file = self.out / "state" / "last_values.json"
        values = json.loads(values_file.read_text()) if values_file.exists() else {}
        last_cmd = {}                                       # users' latest setpoint, mode and output entries
        for c in self.s.commands:
            last_cmd.pop(c["tag"], None)
            last_cmd[c["tag"]] = c["value"]
        for lane in self.s.lanes:
            if lane.prefix in values and hasattr(lane.plant, "resume_from"):
                lane.plant.resume_from({k: v for k, v in values[lane.prefix].items() if v is not None})
            for tag, value in last_cmd.items():
                if tag.split(":", 1)[0] == lane.prefix:
                    try:
                        lane.plant.set(tag.split(":", 1)[1], value)
                    except (ValueError, KeyError):
                        pass
        self.s.retired = {p: k for p, k in old["units"].items() if p not in {ln.prefix for ln in self.s.lanes}}
        self.s.upgrades = old.get("upgrades", []) + [dict(time_utc=t0, code=self.code, site_sha256=self.cfg["sha256"])]
        self.s.journal.append((k0, (self._t(k0), UPGRADE_TAG, None, None, UPGRADE_USER,
                                    "simulator upgraded: plants restarted from normal operation, with the "
                                    "users' setpoints and modes and the inventories the plant carries over")))
        self.replay = {}                                    # commands handled after the seam: again, on the new code
        for cid, ms, tag, value, user, note in self.inbox.handled_after(seam_ms):
            self.replay.setdefault(max(k0, (ms - start_ms) // dt_ms), []).append((cid, tag, value, user, note))
        self.log(f"upgraded: history kept to {_iso(seam_ms)}, new code from {t0}")

    # ---- state
    def _new_state(self, backfill_days, start, at=None):
        """at=(start_ms, k0): an upgraded run's state, starting at scan k0 of the existing history (fresh plants,
        seeds and generators derived from k0 so the new noise doesn't repeat the old)."""
        cfg = self.cfg
        s = _State()
        s.sha256 = cfg["sha256"]
        s.dt_ms = int(round(self.units[0].dt * 1000))
        if any(int(round(u.dt * 1000)) != s.dt_ms for u in self.units):
            raise ValueError("every unit of a live site needs the same scan time")
        now_ms = int(self.clock() * 1000) // 60000 * 60000           # the start moment, on a whole minute
        s.live_ms = now_ms
        k0 = 0
        if at is not None:
            s.start_ms, k0 = at
            s.live_ms = s.start_ms + k0 * s.dt_ms                     # no backfill: catch up from the seam
        elif start is not None:
            s.start_ms = H._ms(pd.Timestamp(start).tz_localize("UTC") if pd.Timestamp(start).tz is None
                               else pd.Timestamp(start))
        else:
            days = cfg["backfill_days"] if backfill_days is None else backfill_days
            s.start_ms = (now_ms - int(round(days * 86400000))) // 60000 * 60000
        st = pd.Timestamp(s.start_ms + k0 * s.dt_ms, unit="ms", tz="UTC")
        hour0 = (st.hour + st.minute / 60 + st.second / 3600 + cfg["utc_offset_hours"]) % 24
        s.k, s.lanes, s.journal, s.commands, s.upgrades, s.retired = k0, [], [], [], [], {}
        streams = {}
        for spec in cfg["units"]:
            unit = spec["unit"]
            seed, gen_seed = spec["seed"], spec["gen_seed"]
            if k0:
                seed = int(np.random.SeedSequence([seed, k0]).generate_state(1)[0])
                gen_seed = np.random.SeedSequence([int(gen_seed.generate_state(1)[0]), k0])
            if spec["upstream"]:
                plant = unit.make_plant(seed=seed, start_hour_local=hour0,
                                        streams=pd.DataFrame([streams[spec["upstream"]]]))
                if not hasattr(plant, "feed"):
                    raise ValueError(f"{spec['prefix']}: a downstream unit's plant needs feed(row)")
            else:
                plant = unit.make_plant(seed=seed, start_hour_local=hour0)
            if hasattr(plant, "streams"):
                streams[spec["prefix"]] = plant.streams()
            s.lanes.append(_Lane(spec, plant, Generator(unit, gen_seed, spec["generator"], spec["script"],
                                                        start_day=k0 * s.dt_ms / 86400000)))
            s.lanes[-1].k0 = k0
        return s

    def _t(self, k):
        return self.s.start_ms + k * self.s.dt_ms

    def _checkpoint(self):
        tmp = self.ckpt.with_suffix(".tmp")
        tmp.write_bytes(pickle.dumps(self.s, protocol=pickle.HIGHEST_PROTOCOL))
        os.replace(tmp, self.ckpt)
        key = dict(site=self.cfg["name"], seed=self.cfg["seed"], start=_iso(self.s.start_ms),
                   end=_iso(self._t(self.s.k - 1)), live_from=_iso(self.s.live_ms),
                   units={**self.s.retired, **{ln.prefix: ln.key for ln in self.s.lanes}}, commands=self.s.commands,
                   upgrades=self.s.upgrades)
        last = {ln.prefix: {n.split(":", 1)[1]: (None if b else float(x)) for n, x, b in zip(names, ln.last, ln.last_bad)}
                for ln, names in zip(self.s.lanes, self.names) if ln.last is not None}
        tmp = self.out / "state" / "last_values.json.tmp"
        tmp.write_text(json.dumps(last))
        os.replace(tmp, self.out / "state" / "last_values.json")
        tmp = self.out / "key" / "answer_key.json.tmp"
        tmp.write_text(json.dumps(key, indent=2))
        os.replace(tmp, self.out / "key" / "answer_key.json")
        self._ckpt_wall, self._ckpt_k = self.clock(), self.s.k

    # ---- one scan
    def _command(self, k, lane, unit, tag, value, user, note):
        """Apply one command at scan k; returns (status, reason)."""
        local = tag.split(":", 1)[1]
        if local not in unit.names:
            return "rejected", f"unknown tag {tag}"
        prev = float(lane.last[unit.names.index(local)]) if lane.last is not None else None
        try:
            lane.plant.set(local, value)
        except (ValueError, KeyError) as e:
            return "rejected", str(e) or f"cannot set {tag}"
        self.s.journal.append((k, (self._t(k), tag, prev, float(value), user, note)))
        self.s.commands.append(dict(time_utc=_iso(self._t(k)), tag=tag, value=float(value), user=user, note=note))
        return "applied", None

    def _handle_commands(self, k, cmds):
        for cid, tag, value, user, note in cmds:
            prefix = tag.split(":", 1)[0] if ":" in tag else None
            li = next((i for i, ln in enumerate(self.s.lanes) if ln.prefix == prefix), None)
            if li is None:
                status, reason = "rejected", f"tag must start with a unit prefix: {[ln.prefix for ln in self.s.lanes]}"
            else:
                status, reason = self._command(k, self.s.lanes[li], self.units[li], tag, value, user, note)
            self.inbox.mark(cid, status, self._t(k), reason)

    def _event(self, k, lane, unit, e, new_stuck, spikes):
        t = self._t(k)
        p = lane.prefix
        if e["kind"] == "fault":
            lane.faults.append(e)
            f = unit.faults[e["type"]]
            lane.key["faults"].append(dict(
                type=e["type"], start_utc=_iso(self.s.start_ms + round(e["start_day"] * 86400000)), end_utc=_iso(self.s.start_ms + round(e["end_day"] * 86400000)),
                magnitude=e["magnitude"], magnitude_units=f["units"], onset_ramp_hours=e["ramp_hours"],
                root_cause=f["cause"], evidence_tags=[f"{p}:{x}" for x in f["evidence"]]))
        elif e["kind"] == "action":
            j = unit.names.index(e["tag"])
            prev = float(lane.last[j]) if lane.last is not None else None
            try:
                lane.plant.set(e["tag"], e["value"])
            except (ValueError, KeyError):
                return
            lane.key["operator_actions"].append(dict(time_utc=_iso(t), tag=f"{p}:{e['tag']}", value=e["value"],
                                                     note=e["note"]))
            self.s.journal.append((k, (t, f"{p}:{e['tag']}", prev, float(e["value"]), DISTRACTOR_USER, e["note"])))
        elif e["kind"] == "outage":
            cols = [j for j, tg in enumerate(unit.tags) if tg.node == e["node"]]
            lane.bad_until[cols] = k + int(e["minutes"] * 60 / unit.dt)
            lane.key["artifacts"]["outages"].append(dict(node=f"{p}:{e['node']}", start_utc=_iso(t),
                                                         minutes=e["minutes"]))
        elif e["kind"] == "stuck":
            new_stuck.append((unit.names.index(e["tag"]), k + int(e["minutes"] * 60 / unit.dt)))
            lane.key["artifacts"]["stuck"].append(dict(tag=f"{p}:{e['tag']}", start_utc=_iso(t),
                                                       minutes=e["minutes"]))
        elif e["kind"] == "spike":
            spikes.append(e)
            lane.key["artifacts"]["spikes"].append(dict(tag=f"{p}:{e['tag']}", time_utc=_iso(t)))

    def _scan(self, k, cmds):
        dt_day = self.s.dt_ms / 86400000
        t_day = k * dt_day
        per_min = 60000 // self.s.dt_ms
        streams = {}
        if cmds:
            self._handle_commands(k, cmds)
        for lane, unit in zip(self.s.lanes, self.units):
            if lane.upstream and k % per_min == 0 and k > 0:
                lane.plant.feed(streams[lane.upstream])
            names = unit.names
            value_of = lambda tag: float(lane.last[names.index(tag)])
            new_stuck, spikes = [], []
            for e in lane.gen.poll(t_day, value_of):
                self._event(k, lane, unit, e, new_stuck, spikes)
            lane.faults = [f for f in lane.faults if t_day <= f["end_day"] + 0.5 / 24]
            lane.plant.apply_faults([(f["type"], _shape(t_day, f) * f["magnitude"]) for f in lane.faults])
            if hasattr(lane.plant, "streams") and k % per_min == 0:
                streams[lane.prefix] = lane.plant.streams()
            row = np.asarray(lane.plant.step(), dtype=np.float32)
            for j, until in new_stuck:
                lane.stuck_val[j], lane.stuck_until[j] = row[j], until
            stuck = k < lane.stuck_until
            row[stuck] = lane.stuck_val[stuck]
            for e in spikes:
                j = names.index(e["tag"])
                tg = unit.tags[j]
                row[j] = np.clip(row[j] + e["sign"] * e["frac"] * tg.span, tg.lo, tg.hi)
            bad = k < lane.bad_until
            lane.rows.append(row)
            lane.bads.append(bad)
            lane.last, lane.last_bad = row, bad

    # ---- blocks and the loop
    def _flush(self, phase):
        k_last = self.s.k - 1
        t_last = self._t(k_last)
        points, snapshot = [], []
        for lane, names in zip(self.s.lanes, self.names):
            if lane.rows:
                rows, cols, vals, q = lane.comp.push(np.array(lane.rows), np.array(lane.bads))
                lane.rows, lane.bads = [], []
                ts = self.s.start_ms + (lane.k0 + rows) * self.s.dt_ms
                v = np.where(np.isnan(vals), None, vals.astype(float))
                points += list(zip(np.array(names)[cols].tolist(), ts.tolist(), v.tolist(), q.astype(int).tolist()))
            if lane.last is not None:
                snapshot += [(n, t_last, None if b else float(x), H.BAD if b else H.GOOD)
                             for n, x, b in zip(names, lane.last, lane.last_bad)]
        done = [j for kk, j in self.s.journal if kk < k_last]  # entries of the latest scan wait (see rollback)
        self.s.journal = [(kk, j) for kk, j in self.s.journal if kk >= k_last]
        points.sort(key=lambda r: (r[1], r[0]))
        self.writer.write(points, snapshot, done, t_last, phase)

    def phase(self):
        if self._t(self.s.k) < self.s.live_ms:
            return "backfill"
        return "catchup" if self.clock() * 1000 - self._t(self.s.k) > CATCHUP_S * 1000 else "live"

    def run(self, until=None, stop=None):
        """Run until `until` (a time: the scans before it are simulated; 'now' = the start moment, i.e. only the
        backfill) or until stop() returns True. Checkpoints on the way and on a normal exit; after an error the next
        start resumes from the last checkpoint."""
        stop = stop or (lambda: False)
        if until == "now":
            until_k = math.ceil((self.s.live_ms - self.s.start_ms) / self.s.dt_ms)
        elif until is not None:
            until_k = math.ceil((H._ms(pd.Timestamp(until)) - self.s.start_ms) / self.s.dt_ms)
        else:
            until_k = None
        day_logged = self.s.k * self.s.dt_ms // 86400000
        last_phase = None
        try:
            while not stop():
                now = self.clock()
                due = int((now * 1000 - self.s.start_ms) // self.s.dt_ms) + 1      # scans at or before now
                if until_k is not None:
                    if self.s.k >= until_k:
                        break
                    due = min(due, until_k)
                if self.s.k >= due:
                    self.sleep(max(0.05, min(self.s.dt_ms / 1000, (self._t(self.s.k) / 1000) - now)))
                    continue
                phase = self.phase()
                if phase != last_phase:
                    self.log(f"phase {phase} at {_iso(self._t(self.s.k))}")
                    last_phase = phase
                cmds = self.inbox.pending() if phase == "live" else []
                for _ in range(min(due - self.s.k, BLOCK)):
                    self._scan(self.s.k, self.replay.pop(self.s.k, []) + cmds)
                    cmds = []
                    self.s.k += 1
                self._flush(phase)
                if ((self.s.k - self._ckpt_k) * self.s.dt_ms >= CHECKPOINT_SIM_S * 1000
                        and self.clock() - self._ckpt_wall >= CHECKPOINT_WALL_S):
                    self._checkpoint()
                day = self.s.k * self.s.dt_ms // 86400000
                if phase != "live" and day > day_logged:
                    day_logged = day
                    self.log(f"{phase}: {_iso(self._t(self.s.k))[:10]} (day {day})")
            if self.s.k > 0:
                self._checkpoint()
        finally:
            self.writer.close()
