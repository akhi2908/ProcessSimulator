import sys
import xml.etree.ElementTree as ET
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "app"))
import pid  # noqa: E402

from ammsim.tags import NAMES, TAGS  # noqa: E402

META = {t.name: {"description": t.desc, "units": t.units} for t in TAGS}


def test_every_tag_placed_exactly_once():
    placed = Counter(pid.placed_tags())
    assert set(placed) == set(NAMES)
    assert all(n == 1 for n in placed.values())


def test_svg_is_well_formed_and_shows_states():
    values = {n: (1.0, 0) for n in NAMES}
    values["PI-501"] = (float("nan"), 2)
    values["LIC-501.MODE"] = (0.0, 0)
    svg = pid.render(values, META, "now")
    ET.fromstring(svg)                                   # valid XML
    assert "BAD" in svg and ">MAN<" in svg
    for eq in ("R-501", "V-502", "K-402", "H-502", "H-501", "E-503", "H-583"):
        assert eq in svg


def test_bubbles_inside_canvas():
    for _, name, x, y, _ in pid.INSTRUMENTS:
        assert 20 <= x <= pid.W - 20 and 20 <= y <= pid.H - 20, name
