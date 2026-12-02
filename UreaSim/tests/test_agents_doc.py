"""AGENTS.md (repo root) names this unit's fault types and control loops; keep it in step with the code."""
from pathlib import Path

from ureasim.plant import CONTROLLERS
from ureasim.scenario import FAULTS

DOC = (Path(__file__).resolve().parents[2] / "AGENTS.md").read_text()


def test_agents_doc_lists_every_fault_type():
    for f in FAULTS:
        assert f"`{f}`" in DOC, f


def test_agents_doc_lists_every_control_loop():
    for loop in CONTROLLERS:
        assert loop in DOC, loop
