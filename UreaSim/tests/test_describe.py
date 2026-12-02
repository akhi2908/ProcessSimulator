from ureasim.describe import TEMPLATE, build
from ureasim.tags import NAMES


def test_every_tag_documented():
    doc = build()
    for name in NAMES:
        assert f"`{name}`" in doc, name


def test_physics_section_is_verbatim():
    assert TEMPLATE.read_text().strip() in build()
    assert "milestone 7" not in build()                    # the stub is gone
