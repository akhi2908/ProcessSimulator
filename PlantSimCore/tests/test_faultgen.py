"""The live fault generator (ADR 0008): seeded, quiet start, no overlap in a unit, rates, scripts, reverts."""
import numpy as np
import pytest

from plantsim.faultgen import Generator
from toyunit import UNIT

DAY = 86400 / UNIT.dt


def _events(gen, days, value_of=None, every=6):
    """Poll once per minute (every 6 scans) for `days`; returns all events."""
    value_of = value_of or (lambda tag: 1 if tag.endswith(".MODE") else 50.0)
    out = []
    for k in range(0, int(days * DAY), every):
        out += gen.poll(k / DAY, value_of)
    return out


def test_same_seed_same_events_and_different_seed_differs():
    a, b, c = (_events(Generator(UNIT, s), 60) for s in (1, 1, 2))
    assert a == b and a != c and len(a) > 50


def test_quiet_start():
    ev = _events(Generator(UNIT, 4, dict(quiet_days=7)), 30)
    first = min(e.get("start_day", e.get("day")) for e in ev)
    assert 7 <= first and any(e["kind"] == "fault" for e in ev)


def test_faults_do_not_overlap_and_match_the_rates():
    ev = _events(Generator(UNIT, 5, dict(quiet_days=0)), 400, every=60)
    faults = [e for e in ev if e["kind"] == "fault"]
    for f, g in zip(faults, faults[1:]):
        assert g["start_day"] > f["end_day"] + 0.5 / 24 + 1 - 1e-9          # ramp-down, then at least a day
    for f in faults:
        live = UNIT.faults[f["type"]]["live"]
        assert live["magnitude"][0] <= f["magnitude"] <= live["magnitude"][1]
        assert live["days"][0] <= f["end_day"] - f["start_day"] <= live["days"][1] + 1e-3
    share = sum(f["end_day"] - f["start_day"] for f in faults) / 400
    assert 0.3 < share < 0.55                                               # ~3 days on, ~4.1 days off
    actions = [e for e in ev if e["kind"] == "action"]
    assert 130 < len(actions) / 2 < 250                                    # change + revert pairs, one every ~2 days
    for kind, rate in [("outage", 0.1), ("stuck", 0.07), ("spike", 1.0)]:
        n = sum(e["kind"] == kind for e in ev)
        assert abs(n - rate * 400) < 4 * np.sqrt(rate * 400) + 2, kind


def test_overlap_allowed_when_configured():
    ev = _events(Generator(UNIT, 5, dict(quiet_days=0, overlap=True, fault_gap_days=0.5, fault_gap_min_days=0.1)),
                 100, every=60)
    f = [e for e in ev if e["kind"] == "fault"]
    assert any(g["start_day"] < e["end_day"] for e, g in zip(f, f[1:]))


def test_actions_are_reverted_to_the_value_before():
    ev = [e for e in _events(Generator(UNIT, 6, dict(quiet_days=0)), 40) if e["kind"] == "action"]
    sp = [e for e in ev if e["tag"] == "LIC-1.SP"]
    assert sp and all(a["value"] != 50.0 and b["value"] == 50.0 for a, b in zip(sp[::2], sp[1::2]))
    mode = [e["value"] for e in ev if e["tag"] == "LIC-1.MODE"]
    assert mode and mode[::2] == [0] * len(mode[::2]) and mode[1::2] == [1] * len(mode[1::2])
    assert all(a["day"] < b["day"] for a, b in zip(ev, ev[1:]))


def test_no_man_spell_on_a_loop_already_in_man():
    ev = _events(Generator(UNIT, 6, dict(quiet_days=0)), 40, value_of=lambda tag: 0 if tag.endswith(".MODE") else 50)
    assert not [e for e in ev if e["kind"] == "action" and e["tag"] == "LIC-1.MODE"]


def test_script_only_and_events_on_the_scan_grid():
    script = dict(faults=[dict(type="level_bias", start_day=0.5, end_day=1.0)],
                  actions=[dict(day=0.2001, tag="LIC-1.SP", value=55, note="x")],
                  outages=[dict(node="NODE-B", day=0.3, minutes=20)])
    ev = _events(Generator(UNIT, 1, dict(random=False), script), 3, every=1)
    assert [e["kind"] for e in ev] == ["action", "outage", "fault"]
    assert ev[2]["magnitude"] == UNIT.faults["level_bias"]["default"]
    assert ev[0]["day"] * DAY == pytest.approx(round(ev[0]["day"] * DAY)) and ev[0]["day"] >= 0.2001


def test_bad_settings_rejected():
    with pytest.raises(ValueError, match="unknown generator"):
        Generator(UNIT, 1, dict(faults_per_day=3))
    with pytest.raises(ValueError, match="unknown fault"):
        Generator(UNIT, 1, script=dict(faults=[dict(type="nope", start_day=1, end_day=2)]))
