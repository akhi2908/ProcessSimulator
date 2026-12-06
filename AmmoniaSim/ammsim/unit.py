"""AmmoniaSim as a plantsim unit."""
from plantsim.unit import Unit

from . import params as P
from .describe import build
from .plant import Plant
from .scenario import ACTIONS, FAULTS
from .tags import TAGS

UNIT = Unit(name="ammsim", title="Ammonia synthesis loop", tags=TAGS, faults=FAULTS, dt=P.DT, make_plant=Plant,
            describe=build, actions=ACTIONS)
