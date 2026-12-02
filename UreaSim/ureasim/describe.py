"""Builds PROCESS_DESCRIPTION.md: fixed physics text from templates/process_physics.md, and tables generated from the
model's parameters and tag registry so they cannot disagree with the code."""
from pathlib import Path

from plantsim.describe import build as build_description

from . import params as P
from .plant import CONTROLLERS
from .tags import TAGS

TEMPLATE = Path(__file__).resolve().parent.parent / "templates" / "process_physics.md"
FLOWSHEET = (
    "A generic CO2-stripping urea plant, not modelled on any specific plant or licensor. Fresh CO2 strips the reactor "
    "effluent in the HP stripper; the stripper gas, fresh NH3 and the carbamate recycle condense in the HP carbamate "
    "condenser, which raises LP steam and feeds the reactor. The stripper bottoms are decomposed at low pressure, the "
    "recovered carbamate is pumped back, and the urea solution is concentrated to a melt in a vacuum evaporator.")


def build():
    design = [
        ("Urea production", f"{P.UREA_T_D:,.0f} t/d"),
        ("Synthesis pressure", f"{P.P_REACTOR} bar"),
        ("Reactor feed NH3/CO2, H2O/CO2", f"{P.NC_RATIO}, {P.HC_RATIO} mol/mol"),
        ("Reactor temperature, inlet to outlet", f"{P.T_IN} to {P.T_OUT} degC"),
        ("Reactor CO2 conversion", f"{100 * P.X_CO2_DESIGN:.0f} %"),
        ("Condenser steam drum", f"{P.P_DRUM} bar a"),
        ("LP decomposition", f"{P.P_LP} bar"),
        ("Melt", f"{P.MELT_WT} wt% urea at {P.T_EVAP} degC"),
        ("DCS scan", f"{P.DT:.0f} s"),
    ]
    return build_description("Urea synthesis and evaporation", "ureasim", FLOWSHEET, design, TEMPLATE, CONTROLLERS,
                             TAGS)
