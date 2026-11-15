"""P&ID-style display: equipment symbols, process lines, ISA instrument bubbles at their physical location,
and live values. Returns an SVG string (the viewer embeds it as an image: st.html strips inline SVG).

Conventions: thick dark lines are process, dashed lines are control signals, bubbles with a horizontal bar are
DCS (shared display) functions. Colour is reserved for abnormal states (bad quality magenta, MAN amber).
"""
from html import escape

W, H = 1960, 960
LINE, EQ, SIG, TXT, DIM, FILL = "#2b2b2b", "#3c3c3c", "#6a6a6a", "#111", "#555", "#ececec"
BAD, MAN = "#c000c0", "#d08000"
DECIMALS = {"degC": 1, "barg": 1, "%": 1, "mol/mol": 3, "ppm": 1, "t/h": 1, "kg/h": 1, "kW": 0, "rpm": 0,
            "mol%": 2, "-": 0}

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
    out = []
    for kind, name, *_ in INSTRUMENTS:
        out += [f"{name}.{s}" for s in ("PV", "SP", "OP", "MODE")] if kind == "ctl" else \
               [f"{name}.PV", f"{name}.SP"] if kind == "spd" else [name]
    return out + list(POS_TAGS.values())


# ------------------------------------------------------------------ primitives
def _t(x, y, s, size=11, anchor="start", color=TXT, weight="normal", family="sans-serif"):
    return (f'<text x="{x}" y="{y}" font-size="{size}" text-anchor="{anchor}" fill="{color}" '
            f'font-weight="{weight}" font-family="{family}">{escape(str(s))}</text>')


def _pipe(*pts, arrow=True):
    d = " ".join(f"{x},{y}" for x, y in pts)
    m = ' marker-end="url(#arr)"' if arrow else ""
    return f'<polyline points="{d}" fill="none" stroke="{LINE}" stroke-width="2.2"{m}/>'


def _signal(*pts):
    d = " ".join(f"{x},{y}" for x, y in pts)
    return f'<polyline points="{d}" fill="none" stroke="{SIG}" stroke-width="1" stroke-dasharray="5,4"/>'


def _exchanger(x, y, tag, label):
    return (f'<circle cx="{x}" cy="{y}" r="28" fill="{FILL}" stroke="{EQ}" stroke-width="2"/>'
            f'<polyline points="{x - 28},{y} {x - 14},{y - 12} {x},{y + 12} {x + 14},{y - 12} {x + 28},{y}" '
            f'fill="none" stroke="{EQ}" stroke-width="1.5"/>' + _t(x + 30, y + 40, tag, 12, weight="bold")
            + _t(x + 30, y + 52, label, 10, color=DIM))


def _compressor(x, y, tag, label, label_dy=52):
    return (f'<circle cx="{x}" cy="{y}" r="24" fill="{FILL}" stroke="{EQ}" stroke-width="2"/>'
            f'<polygon points="{x - 18},{y - 15} {x + 18},{y - 7} {x + 18},{y + 7} {x - 18},{y + 15}" fill="none" '
            f'stroke="{EQ}" stroke-width="1.5"/>' + _t(x + 30, y - 18, tag, 12, weight="bold")
            + _t(x + 30, y - 6, label, 10, color=DIM))


def _valve(x, y, orient):
    if orient == "h":
        pts = f"{x - 11},{y - 8} {x + 11},{y + 8} {x + 11},{y - 8} {x - 11},{y + 8}"
        stem = f'<line x1="{x}" y1="{y}" x2="{x}" y2="{y - 14}" stroke="{EQ}"/>'
    else:
        pts = f"{x - 8},{y - 11} {x + 8},{y + 11} {x - 8},{y + 11} {x + 8},{y - 11}"
        stem = f'<line x1="{x}" y1="{y}" x2="{x + 14}" y2="{y}" stroke="{EQ}"/>'
    return f'<polygon points="{pts}" fill="{FILL}" stroke="{EQ}" stroke-width="1.6"/>' + stem


def _fmt(tag, values, meta):
    v = values.get(tag)
    if v is None:
        return "—", DIM
    value, quality = v
    if quality == 2 or value != value:
        return "BAD", BAD
    return f"{value:,.{DECIMALS.get(meta[tag]['units'], 2)}f}", TXT


def _bubble(kind, name, x, y, side, values, meta):
    letters, number = name.split("-")
    pv_tag = name if kind == "ind" else f"{name}.PV"
    pv, pv_c = _fmt(pv_tag, values, meta)
    units = meta[pv_tag]["units"]
    stroke = BAD if pv_c == BAD else EQ
    lines = [(f"{pv} {units}", pv_c, 13, "bold")]
    if kind in ("ctl", "spd"):
        lines.append((f"SP {_fmt(f'{name}.SP', values, meta)[0]}", TXT, 11, "normal"))
    if kind == "ctl":
        mode_v = values.get(f"{name}.MODE", (None, 0))[0]
        man = mode_v is not None and int(round(mode_v)) == 0
        lines.append((f"OP {_fmt(f'{name}.OP', values, meta)[0]} %", TXT, 11, "normal"))
        lines.append(("MAN" if man else "AUTO", MAN if man else DIM, 10, "bold"))
        if man:
            stroke = MAN
    out = [f'<g><title>{escape(name)}: {escape(meta[pv_tag]["description"])}</title>'
           f'<circle cx="{x}" cy="{y}" r="20" fill="#fff" stroke="{stroke}" stroke-width="1.8"/>'
           f'<line x1="{x - 20}" y1="{y}" x2="{x + 20}" y2="{y}" stroke="{stroke}" stroke-width="1"/>',
           _t(x, y - 5, letters, 10, "middle", weight="bold"), _t(x, y + 13, number, 10, "middle")]
    w, lh = 128, 14
    hgt = lh * len(lines) + 6
    bx, by = {"r": (x + 25, y - hgt / 2), "l": (x - 25 - w, y - hgt / 2),
              "t": (x - w / 2, y - 25 - hgt), "b": (x - w / 2, y + 25)}[side]
    out.append(f'<rect x="{bx}" y="{by}" width="{w}" height="{hgt}" fill="#fafafa" stroke="#b5b5b5" rx="2"/>')
    for i, (s, c, size, wt) in enumerate(lines):
        out.append(_t(bx + 5, by + 15 + i * lh, s, size, color=c, weight=wt, family="monospace"))
    out.append("</g>")
    return "".join(out)


# ------------------------------------------------------------------ drawing
def _process():
    s = []
    # converter R-501 with three beds
    s.append(f'<rect x="560" y="110" width="120" height="550" rx="40" fill="{FILL}" stroke="{EQ}" stroke-width="2.5"/>')
    for i, (y0, y1) in enumerate(((170, 290), (320, 440), (470, 610))):
        s.append(f'<rect x="566" y="{y0}" width="108" height="{y1 - y0}" fill="url(#cat)" stroke="{EQ}"/>')
        s.append(_t(620, (y0 + y1) / 2 + 4, f"BED {i + 1}", 11, "middle", weight="bold"))
    s.append(_t(690, 128, "R-501 CONVERTER", 12, weight="bold"))
    # converter feed header and quench lines
    s.append(_pipe((1208, 748), (1208, 800), (440, 800), (440, 150), arrow=False))
    for y in (150, 305, 455):
        s.append(_pipe((440, y), (560, y)))
    s.append(_t(446, 820, "converter feed from E-503", 10, color=DIM))
    # preheat branch through H-502 cold side to converter top
    s.append(_pipe((440, 760), (900, 760), (900, 748)))
    s.append(_pipe((900, 692), (900, 60), (620, 60), (620, 110)))
    # effluent train
    s.append(_pipe((620, 660), (620, 720), (872, 720)))
    s.append(_pipe((928, 720), (1032, 720)))
    s.append(_pipe((1088, 720), (1192, 720)))
    s.append(_pipe((1248, 720), (1352, 720)))
    s.append(_pipe((1408, 720), (1560, 720)))
    s.append(_exchanger(900, 720, "H-502", "feed/effluent preheater"))
    s.append(_exchanger(1060, 720, "H-501", "steam generator"))
    s.append(_exchanger(1220, 720, "E-503", "interchanger"))
    s.append(_exchanger(1380, 720, "H-583", "water cooler"))
    # utilities
    s.append(_pipe((1060, 692), (1060, 540)) + _t(1060, 530, "LP steam", 10, "middle", DIM))
    s.append(_pipe((1060, 805), (1060, 748)) + _t(1060, 818, "BFW", 10, "middle", DIM))
    s.append(_pipe((1368, 560), (1368, 692)) + _t(1362, 645, "CW supply", 10, "end", DIM))
    s.append(_pipe((1392, 692), (1392, 560)) + _t(1398, 645, "CW return", 10, color=DIM))
    # makeup gas
    s.append(_t(1490, 40, "MAKEUP GAS FROM FRONT END", 11, "middle", weight="bold"))
    s.append(_pipe((1490, 48), (1490, 106), arrow=False) + _pipe((1490, 154), (1490, 249), arrow=False)
             + _pipe((1490, 271), (1490, 720)))
    s.append(_compressor(1490, 130, "K-401", "makeup compressor"))
    # separator V-502
    s.append(f'<rect x="1560" y="600" width="100" height="240" rx="30" fill="{FILL}" stroke="{EQ}" stroke-width="2.5"/>')
    s.append(f'<rect x="1562" y="760" width="96" height="70" rx="20" fill="#cfd8e0" stroke="none"/>')
    s.append(_t(1610, 730, "V-502", 12, "middle", weight="bold") + _t(1610, 744, "separator", 10, "middle", DIM))
    # separator vapour -> recycle compressor -> E-503 cold side
    s.append(_pipe((1610, 600), (1610, 560), (1920, 560), (1920, 905), (1406, 905)))
    s.append(_pipe((1354, 905), (1232, 905), (1232, 748)))
    s.append(_compressor(1380, 905, "K-402", "recycle compressor"))
    # purge
    s.append(_pipe((1740, 560), (1740, 491), arrow=False) + _pipe((1740, 469), (1740, 400))
             + _t(1734, 410, "PURGE", 10, "end", DIM))
    # liquid product
    s.append(_pipe((1610, 840), (1610, 880), (1679, 880), arrow=False) + _pipe((1701, 880), (1900, 880))
             + _t(1896, 872, "LIQUID NH3", 10, "end", DIM))
    return "".join(s)


def _valves_and_signals(values, meta):
    pos = {name: (x, y) for kind, name, x, y, _ in INSTRUMENTS}
    s = []
    for v, x, y, orient, ctl, (dx, dy) in VALVES:
        s.append(_valve(x, y, orient))
        bx, by = pos[ctl]
        s.append(_signal((bx, by - 20) if by > y else (bx, by + 20), (x, y)) if orient == "h" else
                 _signal((bx - 20, by), (x + 14, y)))
        label = v
        if v in POS_TAGS:
            p, c = _fmt(POS_TAGS[v], values, meta)
            label = f"{v} {p} %"
            s.append(f'<g><title>{POS_TAGS[v]}: valve position readback</title>'
                     + _t(x + dx, y + dy, label, 10, "middle", c, family="monospace") + "</g>")
        else:
            s.append(_t(x + dx, y + dy, label, 10, "middle", DIM, family="monospace"))
    # AIC-502 output trims the front-end air (signal off the drawing toward the makeup line)
    ax, ay = pos["AIC-502"]
    s.append(_signal((ax - 20, ay), (1500, ay)) + _t(1505, ay - 6, "H/N trim", 9, color=DIM))
    return "".join(s)


def render(values, meta, now_text):
    """values: tag -> (value, quality); meta: tag -> {'description', 'units'}. Returns an SVG string."""
    defs = ('<defs><marker id="arr" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" '
            f'orient="auto-start-reverse"><path d="M0,0 L10,5 L0,10 z" fill="{LINE}"/></marker>'
            '<pattern id="cat" width="8" height="8" patternUnits="userSpaceOnUse">'
            '<circle cx="4" cy="4" r="1.3" fill="#9a9a9a"/></pattern></defs>')
    head = (_t(20, 26, "AMMONIA SYNTHESIS LOOP — P&ID OVERVIEW", 15, weight="bold")
            + _t(20, 44, f"{now_text}   ·   magenta = bad quality   ·   amber = controller in MAN   ·   "
                         "dashed = control signal", 11, color=DIM))
    bubbles = "".join(_bubble(k, n, x, y, side, values, meta) for k, n, x, y, side in INSTRUMENTS)
    return (f'<svg viewBox="0 0 {W} {H}" width="100%" xmlns="http://www.w3.org/2000/svg" '
            f'style="background:#dcdcdc;border-radius:4px">{defs}{head}{_process()}'
            f'{_valves_and_signals(values, meta)}{bubbles}</svg>')
