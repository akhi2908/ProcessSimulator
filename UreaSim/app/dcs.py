"""DCS overview layout for the urea plant: every tag, grouped by process area in flow order.
Rendering (HTML for st.html, ISA-101 style) is plantsim.app.dcs."""
from plantsim.app import dcs as core
from plantsim.app.dcs import BAD, MAN  # noqa: F401  (colours, used by tests)

# Process areas in flow order. ("ctl", loop) is a controller faceplate (PV, SP, OP, MODE); ("ind", tag) is an
# indicator; ("row", [...]) groups items on one line.
TOP = [
    ("CO2 from the ammonia plant, compressor K-101", [("ind", "FI-100"), ("ctl", "PIC-100"), ("ind", "FV-101.POS"),
                                                      ("ind", "FI-101"), ("ind", "FI-103")]),
    ("NH3 from the ammonia plant, storage T-100", [("ind", "FI-104"), ("ind", "LI-100"), ("ind", "FI-105"), ("ctl", "FIC-102"),
                                                   ("ind", "FV-102.POS")]),
    ("HP carbamate condenser E-202 and steam drum D-401", [("ctl", "PIC-201"), ("ind", "PV-401.POS"),
                                                           ("ind", "PI-401"), ("ind", "TI-401"), ("ind", "FI-401"),
                                                           ("ind", "TI-200")]),
    ("Reactor R-201", [("row", [("ind", "TI-201"), ("ind", "TI-202"), ("ind", "TI-203")]), ("ctl", "AIC-201")]),
]
BOTTOM = [   # drawn right to left: stripper -> LP recirculation -> urea solution tank -> evaporator
    ("Vacuum evaporator E-701", [("ctl", "TIC-701"), ("ctl", "PIC-701"), ("ind", "FI-701"), ("ind", "FI-702"),
                                 ("ind", "AI-701"), ("ind", "AI-702")]),
    ("Urea solution tank T-601", [("ctl", "LIC-601"), ("ind", "FI-601")]),
    ("LP recirculation, carbamate tank T-501", [("ctl", "FIC-502"), ("ctl", "LIC-501"), ("ind", "FI-501")]),
    ("HP stripper E-201", [("ctl", "FIC-301"), ("ctl", "LIC-301"), ("ind", "FI-301")]),
]


def layout_tags():
    """Every tag the display shows, in display order."""
    return core.layout_tags(TOP, BOTTOM)


def render(values, meta, now_text):
    """values: tag -> (value, quality); meta: tag -> {'description', 'units'}."""
    return core.render(TOP, BOTTOM, values, meta, now_text, "Urea plant overview",
                       "↓ reactor effluent to the HP stripper",
                       "Stripper gas and the carbamate recycle return to the HP carbamate condenser; fresh CO2 "
                       "strips in E-201.", grow={"HP carbamate condenser E-202 and steam drum D-401": 2})
