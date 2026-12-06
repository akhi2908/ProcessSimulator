"""Builds PROCESS_DESCRIPTION.md: fixed physics text from templates/process_physics.md, and tables generated from the
model's parameters and tag registry so they cannot disagree with the code."""
from pathlib import Path

from plantsim.describe import build as build_description

from . import params as P
from .plant import _O, CONTROLLERS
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
        ("Fresh CO2, fresh NH3", f"{_O['co2_th']:.1f} t/h, {_O['nh3_th']:.1f} t/h"),
        ("HP stripper steam", f"{_O['steam_strip_th']:.1f} t/h at {P.P_HP_STEAM:.0f} bar a"),
        ("Condenser steam drum", f"{P.P_DRUM} bar a"),
        ("LP decomposition", f"{P.P_LP} bar"),
        ("Melt", f"{P.MELT_WT} wt% urea at {P.T_EVAP} degC, {_O['p_evap_mbar']:.0f} mbar a, "
                 f"{_O['melt_th']:.1f} t/h, biuret {P.BIURET_WT} wt%"),
        ("CO2 compressor suction", f"{P.P_CO2_HDR} bar a, vent above {P.P_CO2_VENT} bar a, "
                                   f"capacity {100 * P.CO2_COMP_MAX:.0f} % of design"),
        ("NH3 storage", f"{P.NH3_STORE_CAP_T:,.0f} t"),
        ("NH3 export by ship", f"{P.NH3_SHIP_PARCEL_T:,.0f} t at {P.NH3_SHIP_RATE_TH:.0f} t/h from "
                               f"{100 * P.NH3_SHIP_START:.0f} % storage"),
        ("DCS scan", f"{P.DT:.0f} s"),
    ]
    return build_description("Urea synthesis and evaporation", "ureasim", FLOWSHEET, design, TEMPLATE, CONTROLLERS,
                             TAGS, loops_note="FIC-102 is in cascade: its setpoint is set every scan from the CO2 "
                             "flow FI-101 and the AIC-201 output (see N/C control).")
