"""Web app API (ADR 0012): the same data as the Historian client, JSON-safe; commands only on a live site."""
from pathlib import Path

import pandas as pd
import pytest
import yaml
from fastapi.testclient import TestClient

from plantsim import live as L
from plantsim.api import create_app, thin
from plantsim.historian import Historian
from test_live import T0, FakeClock, run_live, site
from test_site import site_db  # noqa: F401  (fixture)

APP = Path(__file__).parent / "toy_app"


def ms(ts):
    return int((ts - pd.Timestamp(0, tz="UTC")) // pd.Timedelta(1, "ms"))


@pytest.fixture(scope="module")
def client(site_db):  # noqa: F811
    return TestClient(create_app(site_db))


@pytest.fixture(scope="module")
def live_out(tmp_path_factory):
    tmp = tmp_path_factory.mktemp("live")
    cfg = site(tmp, script={})
    text = yaml.safe_load(cfg.read_text())
    for u in text["units"]:
        u["app"] = str(APP)
    cfg.write_text(yaml.safe_dump(text))
    out = tmp / "out"
    run_live(cfg, out, FakeClock(T0), backfill_days=0.2, until="now")
    return out


def test_single_unit_store_is_refused(toy_db):
    with pytest.raises(ValueError, match="single unit"):
        create_app(toy_db)


def test_site_tags_and_latest_match_the_client(client, site_db):  # noqa: F811
    h = Historian(site_db)
    s = client.get("/api/site").json()
    assert s["name"] == "Toy site" and s["phase"] is None and s["now"] == ms(h.now())
    assert [u["prefix"] for u in s["units"]] == ["A", "B"] and s["units"][0]["has_layouts"]
    tags = client.get("/api/tags").json()
    assert [t["tag"] for t in tags] == list(h.tags().tag)
    lat = {r["tag"]: r for r in client.get("/api/latest").json()}
    ref = h.latest().set_index("tag")
    assert set(lat) == set(ref.index)
    r = lat["A:LIC-1.PV"]
    assert r["value"] == pytest.approx(ref.value["A:LIC-1.PV"]) and r["timestamp"] == ms(ref.timestamp["A:LIC-1.PV"])


def test_query_matches_the_client_and_thins_long_windows(client, site_db):  # noqa: F811
    h = Historian(site_db)
    start, end = h.now() - pd.Timedelta(hours=2), h.now()
    ref = h.query("A:LIC-1.PV", start=start, end=end)
    pts = client.get("/api/query", params={"tag": "A:LIC-1.PV", "start": ms(start), "end": ms(end),
                                           "max_points": 100000}).json()["points"]
    before = h.before("A:LIC-1.PV", start)
    assert len(before) == 1 and before.timestamp[0] < start
    assert pts[0][0] == ms(before.timestamp[0])          # where the line enters the window
    assert [p[0] for p in pts[1:]] == [ms(t) for t in ref.timestamp]
    assert [p[2] for p in pts[1:]] == list(ref.quality)
    small = client.get("/api/query", params={"tag": "A:LIC-1.PV", "start": ms(start), "end": ms(end),
                                             "max_points": 20}).json()["points"]
    assert len(ref) > 20 and 0 < len(small) <= 21
    assert small[0][0] == ms(before.timestamp[0])
    assert all(ms(start) <= p[0] <= ms(end) and p[1] is not None for p in small[1:])
    assert h.before("A:LIC-1.PV", h.start()).empty


def test_thin_keeps_short_series_and_averages_good_values():
    t = pd.to_datetime([0, 1000, 2000, 3000], unit="ms", utc=True)
    df = pd.DataFrame({"timestamp": t, "value": [1.0, 3.0, 100.0, 5.0], "quality": [0, 0, 2, 0]})
    assert thin(df, 0, 4000, 10) is df
    out = thin(df, 0, 4000, 2)                         # buckets of 2 s: (1, 3) and (bad 100 left out, 5)
    assert out.value.tolist() == [2.0, 5.0]


def test_layouts_physics_and_events(client, site_db):  # noqa: F811
    svg = client.get("/api/units/A/pid")
    assert svg.status_code == 200 and svg.headers["content-type"].startswith("image/svg+xml") and "<svg" in svg.text
    assert "<" in client.get("/api/units/B/dcs").text
    assert client.get("/api/units/A/physics").text == Historian(site_db).site()["units"][0]["description"]
    assert client.get("/api/units/Z/pid").status_code == 404
    ev = client.get("/api/events").json()
    assert len(ev) == len(Historian(site_db).events())


def test_commands_refused_on_a_replayed_site(client):
    r = client.post("/api/commands", json={"tag": "A:LIC-1.SP", "value": 60, "user": "me"})
    assert r.status_code == 409
    assert client.get("/api/commands").json() == [] and client.get("/api/journal").json() == []


def test_commands_on_a_live_site(live_out):
    c = TestClient(create_app(live_out / "site.sqlite"))
    assert c.get("/api/site").json()["phase"] is not None
    assert c.post("/api/commands", json={"tag": "A:LIC-1.PV", "value": 1, "user": "me"}).status_code == 400
    assert c.post("/api/commands", json={"tag": "A:LIC-1.SP", "value": 1, "user": " "}).status_code == 400
    r = c.post("/api/commands", json={"tag": "A:LIC-1.SP", "value": 60, "user": "web test", "note": "n"})
    assert r.status_code == 200
    cmds = c.get("/api/commands").json()
    assert cmds[0]["id"] == r.json()["id"] and cmds[0]["status"] == "pending" and cmds[0]["user"] == "web test"
    assert L.commands(live_out).tag.tolist() == ["A:LIC-1.SP"]
    assert isinstance(c.get("/api/journal").json(), list)


def test_serve_mounts_a_built_front_end(site_db, tmp_path):  # noqa: F811
    (tmp_path / "index.html").write_text("<!doctype html><title>PlantSim</title>")
    c = TestClient(create_app(site_db, tmp_path))
    assert "PlantSim" in c.get("/").text and c.get("/api/site").status_code == 200
