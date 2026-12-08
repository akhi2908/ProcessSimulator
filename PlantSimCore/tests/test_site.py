"""Site historian: several units' runs merged into one live store, tags prefixed by unit (ADR 0006)."""
import os
import sqlite3
from pathlib import Path

import pytest
import yaml
from streamlit.testing.v1 import AppTest

from plantsim import site as S
from plantsim.historian import Historian

APP = Path(__file__).parent / "toy_app"
VIEWER = Path(S.__file__).parent / "app" / "site_viewer.py"


@pytest.fixture(scope="module")
def site_db(toy_run, tmp_path_factory):
    d = tmp_path_factory.mktemp("site")
    spec = d / "site.yaml"
    spec.write_text(yaml.safe_dump({"name": "Toy site", "units": [
        {"prefix": "A", "title": "Toy tank A", "run": str(toy_run), "app": str(APP)},
        {"prefix": "B", "title": "Toy tank B", "run": str(toy_run), "app": str(APP)}]}))
    db = d / "site.sqlite"
    S.main(["site-replay", str(spec), "--db", str(db), "--speed", "0"])
    return db


def test_tags_prefixed_by_unit(site_db, toy_db):
    tags = Historian(site_db).tags().set_index("tag")
    single = Historian(toy_db).tags()
    assert len(tags) == 2 * len(single)
    assert tags.loc["A:LIC-1.PV", "loop"] == "A:LIC-1" and tags.loc["B:FI-2", "dcs_node"] == "B:NODE-B"
    assert tags.loc["A:FI-1", "description"] == single.set_index("tag").loc["FI-1", "description"]


def test_points_identical_to_the_unit_stores(site_db, toy_db):
    h, one = Historian(site_db), Historian(toy_db)
    assert h.start() == one.start() and h.now() == one.now()
    for p in ("A", "B"):
        a, b = h.query(f"{p}:LIC-1.PV"), one.query("LIC-1.PV")
        assert a.equals(b)
    assert len(h.latest()) == 2 * len(one.latest())
    assert set(h.events().tag) <= {f"{p}:{t}" for p in "AB" for t in one.tags().tag}


def test_site_record(site_db, toy_run):
    site = Historian(site_db).site()
    assert site["name"] == "Toy site" and [u["prefix"] for u in site["units"]] == ["A", "B"]
    assert site["units"][0]["description"] == (toy_run / "PROCESS_DESCRIPTION.md").read_text()
    assert Path(site["units"][0]["app"]).is_absolute()


def test_single_unit_store_has_no_site_record(toy_db):
    assert Historian(toy_db).site() is None


def test_answer_key_not_in_the_store(site_db, toy_run):
    dump = "\n".join(sqlite3.connect(site_db).iterdump())
    assert "root_cause" not in dump and "evidence" not in dump


def test_prefixes_must_be_unique(tmp_path, toy_run):
    spec = tmp_path / "site.yaml"
    spec.write_text(yaml.safe_dump({"name": "x", "units": [{"prefix": "A", "title": "a", "run": str(toy_run)},
                                                           {"prefix": "A", "title": "b", "run": str(toy_run)}]}))
    with pytest.raises(ValueError, match="unique"):
        S.load(spec)


def test_site_viewer_renders(site_db):
    os.environ["PLANTSIM_SITE_DB"] = str(site_db)
    at = AppTest.from_file(str(VIEWER), default_timeout=60).run()
    assert not at.exception
    assert at.radio[0].options == ["Trends", "P&ID", "DCS", "Physics"]
    assert at.selectbox[0].options == ["A: Toy tank A", "B: Toy tank B"]
    at.radio[0].set_value("P&ID").run()                              # Trends view by default
    assert len(at.get("html")) == 1
    at.selectbox[0].set_value("B: Toy tank B")
    at.radio[0].set_value("DCS").run()
    assert not at.exception and len(at.get("html")) == 1
    at.radio[0].set_value("Trends").run()
    assert not at.exception and any("Simulated time" in m.value for m in at.markdown)
    at.radio[0].set_value("Physics").run()
    assert any("Process physics" in m.value for m in at.markdown)
