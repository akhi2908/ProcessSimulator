from plantsim.cli import make_cli
from toyunit import NAMES, TEMPLATE, UNIT


def test_description_covers_every_tag_and_keeps_physics_verbatim():
    doc = UNIT.describe()
    assert doc.startswith("# Toy tank: process description")
    for name in NAMES:
        assert f"`{name}`" in doc, name
    assert TEMPLATE.read_text().strip() in doc
    assert "| lab |" in doc and "| speed |" not in doc    # only the classes the unit uses


def test_describe_command(tmp_path, capsys):
    out = tmp_path / "PD.md"
    make_cli(UNIT)(["describe", "--out", str(out)])
    assert out.read_text() == UNIT.describe()
