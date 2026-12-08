import os
from pathlib import Path

from streamlit.testing.v1 import AppTest

APP = Path(__file__).resolve().parent.parent / "app" / "viewer.py"


def test_viewer_renders(short_db):
    os.environ["UREASIM_DB"] = str(short_db)
    at = AppTest.from_file(str(APP), default_timeout=60).run()
    assert not at.exception
    assert at.radio[0].options == ["Trends", "P&ID", "DCS", "Physics"]
    at.radio[0].set_value("P&ID").run()                              # Trends view by default
    assert len(at.get("html")) == 1
    at.radio[0].set_value("DCS").run()
    assert not at.exception
    at.radio[0].set_value("Trends").run()
    assert not at.exception and any("Simulated time" in m.value for m in at.markdown)
    at.radio[0].set_value("Physics").run()
    assert any("Process physics" in m.value for m in at.markdown)
