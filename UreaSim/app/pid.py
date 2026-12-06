"""P&ID-style display of the urea plant: equipment, process lines and every tag as an ISA bubble at its measurement
point with live values. Drawing primitives are plantsim.app.pid. Returns an SVG string."""
from plantsim.app import pid as core
from plantsim.app.pid import DIM, EQ, FILL, compressor, pipe, signal, text

W, H = 2200, 1020

# Instruments: (kind, name, bubble x, bubble y, value side). kind: ctl (PV/SP/OP/MODE) or ind.
INSTRUMENTS = [
    # CO2 feed and compressor
    ("ind", "FI-103", 130, 90, "r"), ("ind", "FI-100", 40, 250, "r"), ("ctl", "PIC-100", 260, 300, "r"),
    ("ind", "FI-101", 440, 230, "l"),
    # NH3 storage and feed
    ("ind", "FI-104", 60, 345, "r"), ("ind", "LI-100", 230, 470, "r"), ("ind", "FI-105", 50, 640, "r"), ("ctl", "FIC-102", 300, 670, "r"),
    # HP stripper
    ("ctl", "FIC-301", 700, 460, "r"), ("ctl", "LIC-301", 500, 520, "l"), ("ind", "FI-301", 640, 650, "r"),
    # HP carbamate condenser and steam drum
    ("ind", "PI-401", 900, 120, "l"), ("ind", "TI-401", 980, 120, "r"), ("ctl", "PIC-201", 1150, 225, "r"),
    ("ind", "FI-401", 1230, 120, "r"), ("ind", "TI-200", 1300, 380, "l"),
    # reactor
    ("ctl", "AIC-201", 1520, 200, "r"), ("ind", "TI-203", 1520, 290, "r"), ("ind", "TI-202", 1520, 360, "r"),
    ("ind", "TI-201", 1520, 430, "r"),
    # LP recirculation
    ("ctl", "FIC-502", 480, 820, "l"), ("ctl", "LIC-501", 800, 820, "r"), ("ind", "FI-501", 980, 760, "r"),
    # urea solution tank
    ("ctl", "LIC-601", 1270, 800, "r"), ("ind", "FI-601", 1440, 940, "t"),
    # evaporator
    ("ctl", "PIC-701", 1760, 570, "r"), ("ctl", "TIC-701", 1760, 760, "r"), ("ind", "FI-701", 1840, 860, "r"),
    ("ind", "AI-701", 1700, 990, "t"), ("ind", "FI-702", 1850, 990, "t"), ("ind", "AI-702", 2000, 990, "t"),
]
# Control valves: (valve tag, x, y, orientation h|v, controller driving it, position-text offset)
VALVES = [("FV-101", 180, 130, "h", "PIC-100", (0, -14)), ("FV-102", 300, 600, "h", "FIC-102", (0, -16)),
          ("FV-301", 680, 390, "h", "FIC-301", (0, -16)), ("LV-301", 595, 560, "v", "LIC-301", (34, 4)),
          ("PV-401", 1150, 172, "h", "PIC-201", (0, -16)), ("FV-502", 500, 735, "h", "FIC-502", (0, -16)),
          ("LV-501", 860, 900, "h", "LIC-501", (0, -16)), ("LV-601", 1360, 940, "h", "LIC-601", (0, -16)),
          ("TV-701", 1760, 820, "h", "TIC-701", (0, 24)), ("PV-701", 1760, 640, "h", "PIC-701", (0, 24))]
POS_TAGS = {"FV-101": "FV-101.POS", "FV-102": "FV-102.POS", "PV-401": "PV-401.POS"}


def placed_tags():
    return core.placed_tags(INSTRUMENTS, POS_TAGS)


def _vessel(x, y, w, h, tag, label, rx=20):
    return (f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{rx}" fill="{FILL}" stroke="{EQ}" '
            f'stroke-width="2.5"/>' + text(x + w / 2, y + h / 2, tag, 12, "middle", weight="bold")
            + text(x + w / 2, y + h / 2 + 14, label, 10, "middle", DIM))


def _process():
    s = []
    # CO2 from the ammonia plant: suction header, vent, compressor K-101, to the stripper bottom
    s.append(text(20, 152, "CO2 FROM AMMONIA PLANT", 10, color=DIM))
    s.append(pipe((20, 130), (169, 130), arrow=False) + pipe((191, 130), (296, 130)))
    s.append(pipe((60, 130), (60, 72)) + text(66, 76, "VENT", 10, color=DIM))
    s.append(compressor(320, 130, "K-101", "CO2 compressor"))
    s.append(pipe((344, 130), (440, 130), (440, 420), (560, 420)))
    # NH3 from the ammonia plant into storage T-100, to the condenser
    s.append(text(20, 378, "NH3 FROM AMMONIA PLANT", 10, color=DIM))
    s.append(pipe((20, 390), (110, 390), (110, 420)))
    s.append(_vessel(40, 420, 140, 140, "T-100", "NH3 storage", rx=40))
    s.append(pipe((70, 560), (70, 700), (20, 700)) + text(20, 720, "NH3 TO SHIPS", 10, color=DIM))
    s.append(pipe((110, 560), (110, 600), (289, 600), arrow=False) + pipe((311, 600), (880, 600), (880, 310)))
    # reactor R-201 and its effluent to the top of the HP stripper
    s.append(_vessel(1400, 120, 80, 360, "R-201", "reactor", rx=36))
    for y in (240, 360):
        s.append(f'<line x1="1404" y1="{y}" x2="1476" y2="{y}" stroke="{EQ}" stroke-dasharray="4,3"/>')
    s.append(pipe((1440, 120), (1440, 70), (520, 70), (520, 170), (560, 170)))
    # HP stripper E-201: stripper gas to the condenser, HP steam, bottoms to LP
    s.append(_vessel(560, 150, 70, 320, "E-201", "HP stripper", rx=25))
    s.append(pipe((595, 150), (595, 100), (740, 100), (740, 270), (820, 270)))
    s.append(pipe((790, 390), (691, 390), arrow=False) + pipe((669, 390), (630, 390))
             + text(796, 394, "HP STEAM", 10, color=DIM))
    s.append(pipe((595, 470), (595, 549), arrow=False) + pipe((595, 571), (595, 700)))
    # HP carbamate condenser E-202 with steam drum D-401, to the reactor bottom
    s.append(_vessel(820, 230, 240, 80, "E-202", "HP carbamate condenser", rx=30))
    s.append(_vessel(880, 150, 120, 45, "D-401", "", rx=18))
    s.append(f'<line x1="910" y1="195" x2="910" y2="230" stroke="{EQ}" stroke-width="2"/>'
             f'<line x1="970" y1="195" x2="970" y2="230" stroke="{EQ}" stroke-width="2"/>')
    s.append(pipe((1000, 172), (1139, 172), arrow=False) + pipe((1161, 172), (1250, 172))
             + text(1256, 176, "LP STEAM", 10, color=DIM))
    s.append(pipe((1060, 290), (1300, 290), (1300, 470), (1400, 470)))
    # LP decomposer and condenser, carbamate tank T-501, recycle pump to the condenser (through the HP scrubber)
    s.append(_vessel(540, 700, 200, 70, "LP decomposer / condenser", "4 bar", rx=10))
    s.append(text(330, 725, "PROCESS WATER", 10, color=DIM))
    s.append(pipe((330, 735), (489, 735), arrow=False) + pipe((511, 735), (540, 735)))
    s.append(pipe((650, 770), (650, 820)))
    s.append(_vessel(600, 820, 120, 110, "T-501", "carbamate tank", rx=10))
    s.append(pipe((720, 900), (849, 900), arrow=False) + pipe((871, 900), (980, 900), (980, 310)))
    s.append(text(988, 640, "carbamate recycle", 10, color=DIM) + text(988, 652, "via HP scrubber", 10, color=DIM))
    # urea solution to T-601, to the vacuum evaporator E-701
    s.append(pipe((740, 720), (1160, 720), (1160, 740)))
    s.append(_vessel(1100, 740, 120, 160, "T-601", "urea solution", rx=10))
    s.append(pipe((1160, 900), (1160, 940), (1349, 940), arrow=False) + pipe((1371, 940), (1520, 940), (1520, 850),
                                                                            (1560, 850)))
    s.append(_vessel(1560, 680, 120, 220, "E-701", "vacuum evaporator", rx=30))
    s.append(pipe((1800, 820), (1771, 820), arrow=False) + pipe((1749, 820), (1680, 820))
             + text(1806, 824, "LP STEAM", 10, color=DIM))
    s.append(pipe((1620, 680), (1620, 640), (1749, 640), arrow=False) + pipe((1771, 640), (1880, 640))
             + text(1886, 644, "TO VACUUM SYSTEM", 10, color=DIM))
    s.append(pipe((1620, 900), (1620, 990), (2170, 990)) + text(2166, 1010, "UREA MELT TO FINISHING", 10, "end", DIM))
    return "".join(s)


def _valves_and_signals(values, meta):
    s = core.valves_and_signals(INSTRUMENTS, VALVES, POS_TAGS, values, meta)
    # AIC-201 output sets FIC-102's setpoint (NH3/CO2 ratio trim, multiplied by FI-101)
    s += signal((1540, 200), (1620, 200), (1620, 540), (300, 540), (300, 650))
    return s + text(1000, 534, "AIC-201 ratio trim x FI-101 → FIC-102 SP", 9, color=DIM)


def render(values, meta, now_text):
    """values: tag -> (value, quality); meta: tag -> {'description', 'units'}. Returns an SVG string."""
    body = _process() + _valves_and_signals(values, meta) + core.bubbles(INSTRUMENTS, values, meta)
    return core.svg(W, H, "UREA PLANT — P&ID OVERVIEW", now_text, body)
