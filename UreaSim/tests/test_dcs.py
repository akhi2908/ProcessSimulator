import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "app"))
import dcs  # noqa: E402

from ureasim.tags import NAMES, TAGS  # noqa: E402

META = {t.name: {"description": t.desc, "units": t.units} for t in TAGS}


def test_every_tag_shown_exactly_once():
    shown = Counter(dcs.layout_tags())
    assert set(shown) == set(NAMES)
    assert all(n == 1 for n in shown.values())


def test_render_states():
    values = {n: (1.0, 0) for n in NAMES}
    values["PIC-201.PV"] = (float("nan"), 2)      # bad quality
    values["LIC-301.MODE"] = (0.0, 0)             # MAN
    html = dcs.render(values, META, "now")
    for n in NAMES:
        tag = n.rsplit(".", 1)[0] if n.endswith((".PV", ".SP", ".OP", ".MODE")) else n
        assert tag in html
    assert "BAD" in html and "MAN" in html and dcs.BAD in html and dcs.MAN in html
