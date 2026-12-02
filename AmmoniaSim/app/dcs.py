"""DCS overview layout for the ammonia loop: every tag, grouped by process area in flow order.
Rendering (HTML for st.html, ISA-101 style) is plantsim.app.dcs."""
from plantsim.app import dcs as core
from plantsim.app.dcs import BAD, MAN  # noqa: F401  (colours, used by tests)

# Process areas in flow order. ("ctl", loop) is a controller faceplate (PV, SP, OP, MODE);
# ("spd", loop) is a speed controller (PV, SP); ("ind", tag) is an indicator; ("row", [...]) groups items.
TOP = [
    ("Makeup gas (from front end)", [("ctl", "FIC-101"), ("ind", "AI-101"), ("ind", "AI-102"),
                                     ("ind", "AI-103"), ("ind", "JI-101")]),
    ("Recycle compressor K-402", [("spd", "SIC-201"), ("ind", "FI-201"), ("ind", "PI-201"), ("ind", "JI-201")]),
    ("Converter R-501", [
        ("row", [("ind", "TI-300"), ("ind", "TI-301"), ("ind", "AI-301")]),
        ("row", [("ctl", "TIC-301"), ("ind", "TV-301.POS"), ("ind", "TI-311"), ("ind", "TI-312")]),
        ("row", [("ctl", "TIC-302"), ("ind", "TV-302.POS"), ("ind", "TI-321"), ("ind", "TI-322")]),
        ("row", [("ctl", "TIC-303"), ("ind", "TV-303.POS"), ("ind", "TI-331"), ("ind", "TI-332")]),
    ]),
    ("Heat recovery H-502 / H-501 / interchanger", [("ind", "TI-401"), ("ind", "TI-402"), ("ind", "FI-401"),
                                                    ("ind", "TI-403")]),
]
BOTTOM = [   # drawn right to left: cooler -> separator -> loop gas
    ("Loop gas and purge", [("ind", "AI-501"), ("ctl", "AIC-502"), ("ind", "AI-503"), ("ctl", "FIC-503")]),
    ("Separator V-502", [("ind", "PI-501"), ("ind", "TI-501"), ("ctl", "LIC-501"), ("ind", "LV-501.POS"),
                         ("ind", "FI-502")]),
    ("Water cooler H-583", [("ind", "TI-405"), ("ind", "TI-404"), ("ind", "TI-406")]),
]


def layout_tags():
    """Every tag the display shows, in display order."""
    return core.layout_tags(TOP, BOTTOM)


def render(values, meta, now_text):
    """values: tag -> (value, quality); meta: tag -> {'description', 'units'}."""
    return core.render(TOP, BOTTOM, values, meta, now_text, "Ammonia synthesis loop overview",
                       "↓ effluent to water cooler",
                       "Separator vapour returns to K-402 suction; makeup gas joins the loop at V-502.",
                       grow={"Converter R-501": 3})
