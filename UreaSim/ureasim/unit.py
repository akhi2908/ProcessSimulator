"""UreaSim as a plantsim unit."""
from plantsim.unit import Unit

from . import params as P
from .describe import build
from .plant import Plant
from .scenario import ACTIONS, FAULTS
from .tags import TAGS

UNIT = Unit(name="ureasim", title="Urea synthesis and evaporation", tags=TAGS, faults=FAULTS, dt=P.DT,
            make_plant=Plant, describe=build, actions=ACTIONS)
