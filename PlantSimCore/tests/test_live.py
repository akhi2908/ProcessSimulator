"""Live mode (ADR 0008, 0009): the engine stores what batch generate stores, joins the backfill to real time without
a seam, resumes after a restart with no gap or duplicate, takes setpoint commands, and keeps the key out of the
store."""
import json
import sqlite3

import numpy as np
import pandas as pd
import pytest
import yaml

from plantsim import live as L
from plantsim.cli import make_cli
from plantsim.historian import Historian
from toyunit import DOWN, UNIT

T0 = pd.Timestamp("2026-12-05T12:00:00Z").timestamp()
SCRIPT = dict(faults=[dict(type="inflow_step", start_day=0.1, end_day=0.15, ramp_hours=0.5)],
              actions=[dict(day=0.05, tag="LIC-1.SP", value=55, note="test step")],
              outages=[dict(node="NODE-B", day=0.03, minutes=20)],
              stuck=[dict(tag="TI-1", day=0.12, minutes=60)])


class FakeClock:
    def __init__(self, t):
        self.t = t

    def __call__(self):
        return self.t

    def sleep(self, s):
        self.t += s


def site(tmp_path, generator=None, script=SCRIPT, **extra):
    """A two-tank live site: A feeds B."""
    cfg = dict(name="Toy site", seed=9, generator=generator or dict(random=False), **extra, units=[
        dict(prefix="A", unit="toyunit:UNIT", seed=3, script=script),
        dict(prefix="B", unit="toyunit:DOWN", seed=4, upstream="A", script=script)])
    path = tmp_path / "live.yaml"
    path.write_text(yaml.safe_dump(cfg))
    return path


def points(db, prefix=None):
    con = sqlite3.connect(db)
    df = pd.read_sql("SELECT * FROM points ORDER BY ts, tag", con)
    con.close()
    if prefix:
        df = df[df.tag.str.startswith(prefix + ":")].assign(tag=lambda d: d.tag.str.split(":").str[1])
    return df.reset_index(drop=True)


def table(db, name):
    con = sqlite3.connect(db)
    df = pd.read_sql(f"SELECT * FROM {name}", con)
    con.close()
    return df


def run_live(cfg, out, clock, until=None, stop=None, **kw):
    s = L.LiveSite(cfg, out, clock=clock, sleep=clock.sleep, log=lambda *_: None, **kw)
    s.run(until=until, stop=stop)
    return s


def test_live_stores_the_points_batch_generate_stores(tmp_path):
    """A scripted live run equals batch runs of the same scenario (upstream, then downstream with upstream:)."""
    sc = dict(start="2025-06-01T00:00:00Z", days=0.25, **SCRIPT)
    (tmp_path / "a.yaml").write_text(yaml.safe_dump(dict(name="a", seed=3, **sc)))
    (tmp_path / "b.yaml").write_text(yaml.safe_dump(dict(name="b", seed=4, upstream="runA", **sc)))
    make_cli(UNIT)(["generate", str(tmp_path / "a.yaml"), "--out", str(tmp_path / "runA")])
    make_cli(DOWN)(["generate", str(tmp_path / "b.yaml"), "--out", str(tmp_path / "runB")])
    run_live(site(tmp_path), tmp_path / "live", FakeClock(T0), start="2025-06-01", until="2025-06-01T06:00:00Z")
    db = tmp_path / "live" / "site.sqlite"
    for prefix, run in (("A", "runA"), ("B", "runB")):
        batch = pd.read_parquet(tmp_path / run / "historian.parquet")
        batch = batch[batch.timestamp < batch.timestamp.max()]        # the batch run's forced last sample
        live = points(db, prefix)
        assert len(live) == len(batch) > 1000
        b = batch.assign(ts=batch.timestamp.dt.as_unit("ms").astype("int64")).sort_values(["ts", "tag"]).reset_index(drop=True)
        assert (live.tag == b.tag).all() and (live.ts == b.ts).all() and (live.quality == b.quality).all()
        assert np.allclose(live.value.astype(float), b.value.astype(float), equal_nan=True, rtol=0, atol=0)
    key = json.loads((tmp_path / "live" / "key" / "answer_key.json").read_text())
    a = json.loads((tmp_path / "runA" / "key" / "answer_key.json").read_text())
    for k in ("start_utc", "end_utc", "magnitude", "onset_ramp_hours", "root_cause"):
        assert key["units"]["A"]["faults"][0][k] == a["faults"][0][k]
    assert key["units"]["B"]["operator_actions"][0]["time_utc"] == a["operator_actions"][0]["time_utc"]


def test_backfill_joins_real_time_without_a_seam(tmp_path):
    """Backfill, then real time on a fake clock, stores exactly what one fast run over the same span stores."""
    gen = dict(quiet_days=0.1, fault_gap_days=0.3, fault_gap_min_days=0.05, action_gap_days=0.2,
               outages_per_day=2, stuck_per_day=2, spikes_per_day=10)
    cfg = site(tmp_path, generator=gen, script={})
    clock = FakeClock(T0)
    s = run_live(cfg, tmp_path / "rt", clock, backfill_days=1.0, until=pd.Timestamp(T0 + 3600, unit="s", tz="UTC"))
    h = Historian(tmp_path / "rt" / "site.sqlite")
    assert h.phase() == "live" and h.start() == pd.Timestamp(T0 - 86400, unit="s", tz="UTC")
    assert h.now() == pd.Timestamp(T0 + 3600 - 10, unit="s", tz="UTC") and clock.t >= T0 + 3600 - 10
    run_live(cfg, tmp_path / "fast", FakeClock(T0 + 86400), start=pd.Timestamp(s.s.start_ms, unit="ms"),
             until=pd.Timestamp(T0 + 3600, unit="s", tz="UTC"))
    a, b = points(tmp_path / "rt" / "site.sqlite"), points(tmp_path / "fast" / "site.sqlite")
    assert a.equals(b) and len(a) > 1000
    assert table(tmp_path / "rt" / "site.sqlite", "journal").equals(table(tmp_path / "fast" / "site.sqlite", "journal"))
    key = json.loads((tmp_path / "rt" / "key" / "answer_key.json").read_text())
    events = [e for u in key["units"].values() for e in u["faults"] + u["operator_actions"]]
    assert events and min(e.get("start_utc", e.get("time_utc")) for e in events) >= \
        pd.Timestamp(T0 - 86400 + 0.1 * 86400, unit="s", tz="UTC").strftime("%Y-%m-%dT%H:%M:%SZ")   # quiet start


@pytest.mark.parametrize("crash", [False, True])
def test_restart_resumes_with_no_gap_or_duplicate(tmp_path, monkeypatch, crash):
    gen = dict(quiet_days=0.05, fault_gap_days=0.2, fault_gap_min_days=0.05, action_gap_days=0.1,
               outages_per_day=3, stuck_per_day=3, spikes_per_day=20)
    cfg = site(tmp_path, generator=gen, script={})
    until = pd.Timestamp("2025-06-01T12:00:00Z")
    run_live(cfg, tmp_path / "whole", FakeClock(T0), start="2025-06-01", until=until)
    run_live(cfg, tmp_path / "parts", FakeClock(T0), start="2025-06-01", until="2025-06-01T03:17:00Z")
    if crash:          # the process dies after writing 2 more hours, before its next checkpoint
        calls = []

        def die():
            calls.append(1)
            if len(calls) > 3:
                raise RuntimeError("killed")
            return False
        with pytest.raises(RuntimeError):
            run_live(cfg, tmp_path / "parts", FakeClock(T0), until=until, stop=die)
        assert points(tmp_path / "parts" / "site.sqlite").ts.max() > pd.Timestamp("2025-06-01T05:00Z").value // 10**6
    run_live(cfg, tmp_path / "parts", FakeClock(T0), until=until)
    for t in ("points", "journal", "tags"):
        assert table(tmp_path / "whole" / "site.sqlite", t).equals(table(tmp_path / "parts" / "site.sqlite", t)), t
    keys = [json.loads((tmp_path / d / "key" / "answer_key.json").read_text()) for d in ("whole", "parts")]
    assert keys[0] == keys[1]


def test_setpoint_commands(tmp_path):
    cfg = site(tmp_path, script={})
    clock = FakeClock(T0)
    out = tmp_path / "out"
    run_live(cfg, out, clock, backfill_days=0.2, until=pd.Timestamp(T0 + 600, unit="s", tz="UTC"))
    ok = L.submit(out, "A:LIC-1.SP", 65, "alice", "raise the level")
    bad = [L.submit(out, t, v, "bob") for t, v in [("A:FI-1", 3), ("C:LIC-1.SP", 50), ("A:LIC-1.OP", 30), ("LIC-1.SP", 5)]]
    run_live(cfg, out, clock, until=pd.Timestamp(T0 + 4 * 3600, unit="s", tz="UTC"))
    c = L.commands(out).set_index("id")
    assert c.loc[ok, "status"] == "applied" and c.loc[ok, "handled_at"] >= pd.Timestamp(T0 + 600, unit="s", tz="UTC")
    assert (c.loc[bad, "status"] == "rejected").all() and c.loc[bad, "reason"].str.len().gt(0).all()
    h = Historian(out / "site.sqlite")
    j = h.journal()
    assert list(j.user) == ["alice"] and j.tag[0] == "A:LIC-1.SP" and j.previous[0] == 50 and j.value[0] == 65
    pv = h.query("A:LIC-1.PV", start=h.now() - pd.Timedelta("30min"), resample="10min").value
    assert pv.mean() > 62                                                  # the level followed the new setpoint
    assert h.query("B:LIC-1.SP").value.iloc[-1] == 50                     # the other tank is untouched
    key = json.loads((out / "key" / "answer_key.json").read_text())
    assert key["commands"][0]["user"] == "alice" and len(key["commands"]) == 1


def test_commands_wait_for_the_live_phase(tmp_path):
    cfg = site(tmp_path, script={})
    out = tmp_path / "out"
    out.mkdir()
    cid = L.submit(out, "A:LIC-1.SP", 60, "alice")
    run_live(cfg, out, FakeClock(T0), backfill_days=0.2, until="now")
    assert L.commands(out).set_index("id").loc[cid, "status"] == "pending"


def test_store_has_no_key_content_and_snapshot_reads(tmp_path):
    gen = dict(quiet_days=0.02, fault_gap_days=0.1, fault_gap_min_days=0.02)
    out = tmp_path / "out"
    run_live(site(tmp_path, generator=gen, script={}), out, FakeClock(T0), backfill_days=0.5, until="now")
    key = json.loads((out / "key" / "answer_key.json").read_text())
    assert key["units"]["A"]["faults"] and key["live_from"] == pd.Timestamp(T0, unit="s", tz="UTC").strftime(
        "%Y-%m-%dT%H:%M:%SZ")
    raw = (out / "site.sqlite").read_bytes().decode("latin-1")
    assert "root_cause" not in raw and "inflow_step" not in raw and "Upstream flow increase" not in raw
    h = Historian(out / "site.sqlite")
    assert set(h.tags().instrument_class) >= {"level", "status", "lab"}
    latest = h.latest()
    assert len(latest) == 2 * len(UNIT.tags) and (latest.timestamp == h.now()).all()
    q = h.query("A:FI-1")
    assert q.timestamp.iloc[-1] == h.now()                                # the snapshot ends every trend at now
    assert h.site()["units"][1]["prefix"] == "B" and h.phase() == "backfill"


def test_bad_configs(tmp_path):
    with pytest.raises(ValueError, match="listed before"):
        p = tmp_path / "x.yaml"
        p.write_text(yaml.safe_dump(dict(name="x", units=[dict(prefix="B", unit="toyunit:DOWN", upstream="A"),
                                                          dict(prefix="A", unit="toyunit:UNIT")])))
        L.load_config(p)
    out = tmp_path / "out"
    cfg = site(tmp_path, script={})
    run_live(cfg, out, FakeClock(T0), backfill_days=0.01, until="now")
    (out / "state" / "checkpoint.pkl").unlink()
    with pytest.raises(ValueError, match="no checkpoint"):
        L.LiveSite(cfg, out, clock=FakeClock(T0), log=lambda *_: None)
    cfg.write_text(cfg.read_text().replace("seed: 9", "seed: 10"))
    run_live(cfg, out, FakeClock(T0), fresh=True, backfill_days=0.01, until="now")
    cfg.write_text(cfg.read_text().replace("seed: 10", "seed: 11"))
    with pytest.raises(ValueError, match="changed"):
        L.LiveSite(cfg, out, clock=FakeClock(T0), log=lambda *_: None)


def test_site_viewer_renders_a_live_store(tmp_path):
    import os
    from pathlib import Path
    from streamlit.testing.v1 import AppTest
    cfg = site(tmp_path, script={})
    text = yaml.safe_load(cfg.read_text())
    for u in text["units"]:
        u["app"] = str(Path(__file__).parent / "toy_app")
    cfg.write_text(yaml.safe_dump(text))
    out = tmp_path / "out"
    run_live(cfg, out, FakeClock(T0), backfill_days=0.2, until="now")
    os.environ["PLANTSIM_SITE_DB"] = str(out / "site.sqlite")
    at = AppTest.from_file(str(Path(L.__file__).parent / "app" / "site_viewer.py"), default_timeout=60).run()
    assert not at.exception and at.selectbox[0].options == ["A: Toy tank", "B: Toy tank, downstream"]
    for view in ("P&ID", "DCS", "Physics", "Setpoint change"):
        at.radio[0].set_value(view).run()
        assert not at.exception, view
    at.selectbox(key="entry_tag").set_value("A:LIC-1.SP").run()                       # operator entry: queued in the inbox
    at.number_input[0].set_value(60.0)
    at.text_input[0].set_value("viewer test")
    at.button[0].click().run()
    assert not at.exception
    c = L.commands(out)
    assert c[["tag", "value", "user", "status"]].values.tolist() == [["A:LIC-1.SP", 60.0, "viewer test", "pending"]]


def test_resume_with_changed_code_is_refused(tmp_path, monkeypatch):
    out = tmp_path / "out"
    cfg = site(tmp_path, script={})
    run_live(cfg, out, FakeClock(T0), backfill_days=0.01, until="now")
    code = json.loads((out / "state" / "code.json").read_text())
    assert set(code) == {"plantsim", "toyunit"}
    L.LiveSite(cfg, out, clock=FakeClock(T0), log=lambda *_: None)                  # same code: resumes
    real = L.code_fingerprint
    monkeypatch.setattr(L, "code_fingerprint", lambda mods: {**real(mods), "toyunit": "other"})
    with pytest.raises(ValueError, match=r"code \(toyunit\) changed"):
        L.LiveSite(cfg, out, clock=FakeClock(T0), log=lambda *_: None)
    run_live(cfg, out, FakeClock(T0), fresh=True, backfill_days=0.01, until="now")  # a fresh start takes it


def test_code_fingerprint_ignores_comments_and_docstrings(tmp_path, monkeypatch):
    monkeypatch.syspath_prepend(tmp_path)
    src = 'def f(x):\n    return x + 1\n'
    fps = []
    for text in [src, '"""Doc."""\n# note\ndef f(x):\n    """Adds one."""\n\n    return x + 1  # +1\n',
                 src.replace("+ 1", "+ 2")]:
        (tmp_path / "fpmod.py").write_text(text)
        fps.append(L.code_fingerprint(["fpmod"])["fpmod"])
    assert fps[0] == fps[1] != fps[2]


def test_upgrade_keeps_history_and_continues(tmp_path, monkeypatch):
    """ADR 0011: --upgrade keeps the store and key up to the last checkpoint, restarts the plants there with the
    current code, marks the seam in the journal and key, and then resumes normally."""
    out = tmp_path / "out"
    cfg = site(tmp_path, generator=dict(quiet_days=0.0, fault_gap_days=0.05, fault_gap_min_days=0.02), script={})
    run_live(cfg, out, FakeClock(T0), backfill_days=1.0, until="now")
    db = out / "site.sqlite"
    before, key0 = points(db), json.loads((out / "key" / "answer_key.json").read_text())
    seam = pd.Timestamp(key0["end"])
    real = L.code_fingerprint
    monkeypatch.setattr(L, "code_fingerprint", lambda mods: {**real(mods), "toyunit": "new code"})
    with pytest.raises(ValueError, match="changed"):
        L.LiveSite(cfg, out, clock=FakeClock(T0), log=lambda *_: None)
    later = FakeClock(T0 + 3 * 3600)
    s = run_live(cfg, out, later, upgrade=True, until=pd.Timestamp(later.t, unit="s", tz="UTC"))
    after = points(db)
    seam_ms = seam.value // 10**6
    old = before[before.ts <= seam_ms].reset_index(drop=True)
    pd.testing.assert_frame_equal(after[after.ts <= seam_ms].reset_index(drop=True), old)     # history kept
    assert not after.duplicated(["tag", "ts"]).any()
    assert after.ts.max() >= (later.t - 60) * 1000 and (after.ts > seam_ms).sum() > 0
    j = table(db, "journal")
    mark = j[j.tag == L.UPGRADE_TAG]
    assert len(mark) == 1 and mark.ts.iloc[0] == seam_ms + s.s.dt_ms and mark.user.iloc[0] == L.UPGRADE_USER
    key = json.loads((out / "key" / "answer_key.json").read_text())
    assert key["start"] == key0["start"] and len(key["upgrades"]) == 1
    assert key["upgrades"][0]["code"]["toyunit"] == "new code"
    t0, cut = _iso(seam + pd.Timedelta(milliseconds=s.s.dt_ms)), 0
    for p in ("A", "B"):
        old_f, new_f = key0["units"][p]["faults"], key["units"][p]["faults"]
        for f0, f in zip(old_f, new_f):                    # old faults kept; those running at the seam end there
            if f0["end_utc"] > t0:
                assert f == {**f0, "end_utc": t0, "cut_by_upgrade": True}
                cut += 1
            else:
                assert f == f0
        assert all(f["start_utc"] > key0["end"] for f in new_f[len(old_f):])
    assert cut >= 1                                        # the toy faults last 1-5 days: one runs at the seam
    run_live(cfg, out, FakeClock(T0 + 4 * 3600), until=pd.Timestamp(T0 + 4 * 3600, unit="s", tz="UTC"))  # resumes
    assert json.loads((out / "key" / "answer_key.json").read_text())["upgrades"] == key["upgrades"]


def _iso(ts):
    return ts.strftime("%Y-%m-%dT%H:%M:%SZ")


def test_writer_adds_new_tags_to_an_existing_store(tmp_path):
    from plantsim import historian as H
    from toyunit import TAGS
    tags = H.prefix_tags(H.tags_table(TAGS), "A")
    w = L.SQLiteWriter(tmp_path / "s.sqlite")
    w.open(tags.iloc[:-1], dict(name="x"), 0, fresh=True)
    w.close()
    w.open(tags, dict(name="y"), 0, fresh=False)
    w.close()
    assert len(table(tmp_path / "s.sqlite", "tags")) == len(tags)
    assert json.loads(table(tmp_path / "s.sqlite", "meta").set_index("key").value["site"])["name"] == "y"


def test_upgrade_carries_users_setpoints_and_plant_state(tmp_path):
    cfg = site(tmp_path, script={})
    clock = FakeClock(T0)
    out = tmp_path / "out"
    run_live(cfg, out, clock, backfill_days=0.2, until=pd.Timestamp(T0 + 600, unit="s", tz="UTC"))
    L.submit(out, "A:LIC-1.SP", 65, "alice", "raise the level")
    run_live(cfg, out, clock, until=pd.Timestamp(T0 + 3 * 3600, unit="s", tz="UTC"))
    last = json.loads((out / "state" / "last_values.json").read_text())
    assert last["A"]["LIC-1.SP"] == 65 and set(last) == {"A", "B"}
    seam = pd.Timestamp(json.loads((out / "key" / "answer_key.json").read_text())["end"])
    run_live(cfg, out, clock, upgrade=True, until=pd.Timestamp(T0 + 4 * 3600, unit="s", tz="UTC"))
    h = Historian(out / "site.sqlite")
    after = seam + pd.Timedelta(seconds=10)
    assert (h.query("A:LIC-1.SP", start=after).value == 65).all()                   # alice's setpoint kept
    pv = h.query("A:LIC-1.PV", start=seam - pd.Timedelta("10min"), end=after + pd.Timedelta("10min"),
                 resample="1min").set_index("timestamp").value.dropna()
    assert abs(pv[after:].iloc[0] - pv[:seam].iloc[-1]) < 2                         # resume_from: no step
