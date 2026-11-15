import os
from pathlib import Path

from streamlit.testing.v1 import AppTest

APP = Path(__file__).resolve().parent.parent / "app" / "viewer.py"


def test_viewer_renders(short_db):
    os.environ["AMMSIM_DB"] = str(short_db)
    at = AppTest.from_file(str(APP), default_timeout=60).run()
    assert not at.exception
    assert any("Simulated time" in m.value for m in at.markdown) or at.metric
