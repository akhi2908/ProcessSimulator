import os
import xml.etree.ElementTree as ET
from pathlib import Path

from streamlit.testing.v1 import AppTest

import toyunit as T
from plantsim.app import dcs, pid

META = {t.name: {"description": t.desc, "units": t.units} for t in T.TAGS}


def _values():
    v = {n: (1.0, 0) for n in T.NAMES}
    v["FI-2"] = (float("nan"), 2)          # bad quality
    v["LIC-1.MODE"] = (0.0, 0)             # MAN
    return v


def test_dcs_layout_and_states():
    assert sorted(dcs.layout_tags(T.DCS_TOP, T.DCS_BOTTOM)) == sorted(T.NAMES)
    html = dcs.render(T.DCS_TOP, T.DCS_BOTTOM, _values(), META, "now", "Toy", "↓ to outlet", "end note")
    assert "BAD" in html and "MAN" in html and dcs.BAD in html and dcs.MAN in html
    assert "Tank T-1" in html and "end note" in html


def test_pid_primitives_make_valid_svg():
    assert sorted(pid.placed_tags(T.PID_INSTRUMENTS, T.PID_POS_TAGS)) == sorted(T.NAMES)
    body = (pid.pipe((0, 0), (100, 0)) + pid.exchanger(100, 100, "E-1", "cooler")
            + pid.compressor(200, 100, "K-1", "pump")
            + pid.valves_and_signals(T.PID_INSTRUMENTS, T.PID_VALVES, T.PID_POS_TAGS, _values(), META)
            + pid.bubbles(T.PID_INSTRUMENTS, _values(), META))
    svg = pid.svg(640, 480, "TOY", "now", body)
    ET.fromstring(svg)
    assert "BAD" in svg and ">MAN<" in svg and "LV-1 1.0 %" in svg


def test_viewer_renders(toy_db):
    os.environ["TOYSIM_DB"] = str(toy_db)
    at = AppTest.from_file(str(Path(__file__).parent / "toy_viewer.py"), default_timeout=60).run()
    assert not at.exception
    assert at.radio[0].options == ["Trends", "P&ID", "DCS", "Physics"]
    at.radio[0].set_value("P&ID").run()                              # Trends view by default
    assert len(at.get("html")) == 1
    at.radio[0].set_value("DCS").run()
    assert not at.exception and len(at.get("html")) == 1
    at.radio[0].set_value("Trends").run()
    assert not at.exception and any("Simulated time" in m.value for m in at.markdown)
    assert len(at.get("vega_lite_chart")) == 2 and len(at.get("download_button")) == 1
    for y in ["Instrument range", "Manual"]:
        at.radio(key="trend_y").set_value(y).run()
        assert not at.exception and len(at.get("vega_lite_chart")) == 2
    at.radio(key="trend_mode").set_value("Fixed range").run()      # freezes the window shown
    assert not at.exception and len(at.get("vega_lite_chart")) == 2
    at.radio[0].set_value("Physics").run()
    assert any("Process physics" in m.value for m in at.markdown)
