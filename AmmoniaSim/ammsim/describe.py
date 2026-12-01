"""Builds PROCESS_DESCRIPTION.md: fixed physics text from templates/process_physics.md, and tables
generated from the model's parameters and tag registry so they cannot disagree with the code."""
from pathlib import Path

from plantsim.describe import build as build_description

from . import params as P
from .plant import CONTROLLERS
from .tags import TAGS

TEMPLATE = Path(__file__).resolve().parent.parent / "templates" / "process_physics.md"
FLOWSHEET = (
    "A generic world-scale ammonia synthesis loop, not modelled on any specific plant. Makeup gas (H2 and N2 "
    "with traces of CH4 and Ar) joins the loop at the separator V-502. The recycle compressor sends separator "
    "vapour through the interchanger to the three-bed quench converter. The converter effluent is cooled "
    "in H-502, H-501, the interchanger and the water cooler H-583, then the ammonia condenses in V-502. "
    "Liquid ammonia leaves on level control and a small purge removes inerts.")


def build():
    design = [
        ("Makeup gas", f"{P.FEED_KMOLH:,.0f} kmol/h (71 t/h), H2/N2 = {P.FEED_Y['H2'] / P.FEED_Y['N2']:.2f}, "
                       f"inerts {100 * (P.FEED_Y['CH4'] + P.FEED_Y['Ar']):.2f} mol%"),
        ("Converter feed", f"{P.RECYCLE_KMOLH:,.0f} kmol/h at {P.T_CONV_FEED} degC"),
        ("Quench split (beds 1-3)", ", ".join(f"{q:.3f}" for q in P.QUENCH_FRAC) + "; the rest to H-502"),
        ("Catalyst volume (beds 1-3)", ", ".join(f"{v} m3" for v in P.BED_VOLUME) + f", bulk density {P.RHO_CAT:.0f} kg/m3"),
        ("Separator", f"{P.P_SEP} bar, {P.T_SEP} degC"),
        ("Converter pressure rise over separator", f"{P.DP_CONV} bar (recycle compressor)"),
        ("Purge", f"{P.PURGE_KMOLH} kmol/h"),
        ("Liquid NH3 product", f"{P.LIQUID_KMOLH:,.0f} kmol/h, 0.969 mol NH3"),
        ("Cooling water", f"{P.CW_FLOW_KGH / 1000:.0f} t/h at {P.T_CW_NOMINAL} degC nominal supply"),
        ("Gas / catalyst heat capacity", f"{P.CP_GAS} / {P.CP_CAT} J/kg.K"),
        ("Heat of reaction", f"{P.DH_RX / 1e6:.2f} MJ/kg NH3"),
        ("Catalyst activity factor f", f"{P.F_ACTIVITY}"),
        ("DCS scan", f"{P.DT:.0f} s"),
    ]
    return build_description("Ammonia synthesis loop", "ammsim", FLOWSHEET, design, TEMPLATE, CONTROLLERS, TAGS,
                             loops_note="Recycle compressor speed (SIC-201) follows its setpoint with a rate limit.")
