"""P&ID-style display of the ammonia loop: equipment, process lines and every tag as an ISA bubble at its
measurement point with live values. Drawing primitives are plantsim.app.pid. Returns an SVG string."""
from plantsim.app import pid as core
from plantsim.app.pid import DIM, EQ, FILL, compressor, exchanger, pipe, signal, text

W, H = 1960, 960

# Instruments: (kind, name, bubble x, bubble y, value side). kind: ctl (PV/SP/OP/MODE), spd (PV/SP), ind.
INSTRUMENTS = [
    # converter feed header and quench
    ("ctl", "TIC-301", 380, 195, "l"), ("ctl", "TIC-302", 380, 350, "l"), ("ctl", "TIC-303", 380, 500, "l"),
    ("ind", "TI-300", 385, 640, "l"), ("ind", "FI-201", 700, 845, "r"),
    # converter
    ("ind", "TI-311", 720, 230, "r"), ("ind", "TI-312", 720, 285, "r"),
    ("ind", "TI-321", 720, 380, "r"), ("ind", "TI-322", 720, 435, "r"),
    ("ind", "TI-331", 720, 535, "r"), ("ind", "TI-332", 720, 600, "r"),
    ("ind", "AI-301", 760, 680, "r"),
    # heat recovery
    ("ind", "TI-301", 945, 300, "r"), ("ind", "TI-401", 975, 670, "t"), ("ind", "FI-401", 1105, 560, "r"),
    ("ind", "TI-402", 1140, 670, "t"), ("ind", "TI-403", 1305, 800, "b"),
    ("ind", "TI-405", 1335, 595, "l"), ("ind", "TI-406", 1425, 540, "t"), ("ind", "TI-404", 1500, 795, "l"),
    # makeup gas
    ("ind", "JI-101", 1430, 135, "l"), ("ctl", "FIC-101", 1550, 260, "r"),
    ("ind", "AI-101", 1430, 335, "l"), ("ind", "AI-102", 1430, 395, "l"), ("ind", "AI-103", 1430, 455, "l"),
    # separator, loop gas, purge, product
    ("ind", "PI-501", 1700, 620, "r"), ("ind", "TI-501", 1700, 680, "r"), ("ctl", "LIC-501", 1700, 755, "r"),
    ("ind", "FI-502", 1745, 835, "r"),
    ("ctl", "AIC-502", 1560, 360, "r"), ("ind", "AI-501", 1560, 450, "r"), ("ind", "AI-503", 1560, 505, "r"),
    ("ctl", "FIC-503", 1790, 440, "r"),
    # recycle compressor
    ("spd", "SIC-201", 1380, 852, "r"), ("ind", "PI-201", 1195, 860, "l"), ("ind", "JI-201", 1460, 935, "r"),
]
# Control valves: (valve tag, x, y, orientation h|v, controller driving it, position-text offset)
VALVES = [("TV-301", 500, 150, "h", "TIC-301", (0, -16)), ("TV-302", 500, 305, "h", "TIC-302", (0, -16)),
          ("TV-303", 500, 455, "h", "TIC-303", (0, -16)), ("FV-101", 1490, 260, "v", "FIC-101", (-58, 4)),
          ("LV-501", 1690, 880, "h", "LIC-501", (0, -16)), ("FV-503", 1740, 480, "v", "FIC-503", (-34, 4))]
POS_TAGS = {"TV-301": "TV-301.POS", "TV-302": "TV-302.POS", "TV-303": "TV-303.POS", "LV-501": "LV-501.POS"}


def placed_tags():
    return core.placed_tags(INSTRUMENTS, POS_TAGS)


def _process():
    s = []
    # converter R-501 with three beds
    s.append(f'<rect x="560" y="110" width="120" height="550" rx="40" fill="{FILL}" stroke="{EQ}" stroke-width="2.5"/>')
    for i, (y0, y1) in enumerate(((170, 290), (320, 440), (470, 610))):
        s.append(f'<rect x="566" y="{y0}" width="108" height="{y1 - y0}" fill="url(#cat)" stroke="{EQ}"/>')
        s.append(text(620, (y0 + y1) / 2 + 4, f"BED {i + 1}", 11, "middle", weight="bold"))
    s.append(text(690, 128, "R-501 CONVERTER", 12, weight="bold"))
    # converter feed header and quench lines
    s.append(pipe((1208, 748), (1208, 800), (440, 800), (440, 150), arrow=False))
    for y in (150, 305, 455):
        s.append(pipe((440, y), (560, y)))
    s.append(text(446, 820, "converter feed from E-503", 10, color=DIM))
    # preheat branch through H-502 cold side to converter top
    s.append(pipe((440, 760), (900, 760), (900, 748)))
    s.append(pipe((900, 692), (900, 60), (620, 60), (620, 110)))
    # effluent train
    s.append(pipe((620, 660), (620, 720), (872, 720)))
    s.append(pipe((928, 720), (1032, 720)))
    s.append(pipe((1088, 720), (1192, 720)))
    s.append(pipe((1248, 720), (1352, 720)))
    s.append(pipe((1408, 720), (1560, 720)))
    s.append(exchanger(900, 720, "H-502", "feed/effluent preheater"))
    s.append(exchanger(1060, 720, "H-501", "steam generator"))
    s.append(exchanger(1220, 720, "E-503", "interchanger"))
    s.append(exchanger(1380, 720, "H-583", "water cooler"))
    # utilities
    s.append(pipe((1060, 692), (1060, 540)) + text(1060, 530, "LP steam", 10, "middle", DIM))
    s.append(pipe((1060, 805), (1060, 748)) + text(1060, 818, "BFW", 10, "middle", DIM))
    s.append(pipe((1368, 560), (1368, 692)) + text(1362, 645, "CW supply", 10, "end", DIM))
    s.append(pipe((1392, 692), (1392, 560)) + text(1398, 645, "CW return", 10, color=DIM))
    # makeup gas
    s.append(text(1490, 40, "MAKEUP GAS FROM FRONT END", 11, "middle", weight="bold"))
    s.append(pipe((1490, 48), (1490, 106), arrow=False) + pipe((1490, 154), (1490, 249), arrow=False)
             + pipe((1490, 271), (1490, 720)))
    s.append(compressor(1490, 130, "K-401", "makeup compressor"))
    # separator V-502
    s.append(f'<rect x="1560" y="600" width="100" height="240" rx="30" fill="{FILL}" stroke="{EQ}" stroke-width="2.5"/>')
    s.append(f'<rect x="1562" y="760" width="96" height="70" rx="20" fill="#cfd8e0" stroke="none"/>')
    s.append(text(1610, 730, "V-502", 12, "middle", weight="bold") + text(1610, 744, "separator", 10, "middle", DIM))
    # separator vapour -> recycle compressor -> E-503 cold side
    s.append(pipe((1610, 600), (1610, 560), (1920, 560), (1920, 905), (1406, 905)))
    s.append(pipe((1354, 905), (1232, 905), (1232, 748)))
    s.append(compressor(1380, 905, "K-402", "recycle compressor"))
    # purge
    s.append(pipe((1740, 560), (1740, 491), arrow=False) + pipe((1740, 469), (1740, 400))
             + text(1734, 410, "PURGE", 10, "end", DIM))
    # liquid product
    s.append(pipe((1610, 840), (1610, 880), (1679, 880), arrow=False) + pipe((1701, 880), (1900, 880))
             + text(1896, 872, "LIQUID NH3", 10, "end", DIM))
    return "".join(s)


def _valves_and_signals(values, meta):
    s = core.valves_and_signals(INSTRUMENTS, VALVES, POS_TAGS, values, meta)
    # AIC-502 output trims the front-end air (signal off the drawing toward the makeup line)
    ax, ay = next((x, y) for _, name, x, y, _ in INSTRUMENTS if name == "AIC-502")
    return s + signal((ax - 20, ay), (1500, ay)) + text(1505, ay - 6, "H/N trim", 9, color=DIM)


def render(values, meta, now_text):
    """values: tag -> (value, quality); meta: tag -> {'description', 'units'}. Returns an SVG string."""
    body = _process() + _valves_and_signals(values, meta) + core.bubbles(INSTRUMENTS, values, meta)
    return core.svg(W, H, "AMMONIA SYNTHESIS LOOP — P&ID OVERVIEW", now_text, body)
