"""Milestone 0: the pinned core provides what UreaSim is built on."""
import dataclasses

from plantsim.scenario import Scenario


def test_core_supports_downstream_scenarios():
    # UreaSim is fed by AmmoniaSim's streams through the scenario's `upstream` field (PlantSimCore v0.2.0).
    assert "upstream" in {f.name for f in dataclasses.fields(Scenario)}
