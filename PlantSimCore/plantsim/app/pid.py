"""P&ID drawing primitives: equipment symbols, process and signal lines, ISA instrument bubbles with live values.
A unit draws its own flowsheet with these and wraps it with svg(). The viewer embeds the SVG as an image
(st.html strips inline SVG).

Conventions: thick dark lines are process, dashed lines are control signals, bubbles with a horizontal bar are
DCS (shared display) functions. Colour is reserved for abnormal states (bad quality magenta, MAN amber).

A unit's instrument list: (kind, name, bubble x, bubble y, value side l|r|t|b); kind ctl (PV/SP/OP/MODE),
spd (PV/SP) or ind. Control valves: (valve tag, x, y, orientation h|v, controller driving it,
position-text offset). pos_tags: valve tag -> position readback tag.
"""
from html import escape

LINE, EQ, SIG, TXT, DIM, FILL = "#2b2b2b", "#3c3c3c", "#6a6a6a", "#111", "#555", "#ececec"
BAD, MAN = "#c000c0", "#d08000"
DECIMALS = {"degC": 1, "barg": 1, "%": 1, "mol/mol": 3, "ppm": 1, "t/h": 1, "kg/h": 1, "kW": 0, "rpm": 0,
            "mol%": 2, "-": 0}


def placed_tags(instruments, pos_tags):
    out = []
    for kind, name, *_ in instruments:
        out += [f"{name}.{s}" for s in ("PV", "SP", "OP", "MODE")] if kind == "ctl" else \
               [f"{name}.PV", f"{name}.SP"] if kind == "spd" else [name]
    return out + list(pos_tags.values())


def text(x, y, s, size=11, anchor="start", color=TXT, weight="normal", family="sans-serif"):
    return (f'<text x="{x}" y="{y}" font-size="{size}" text-anchor="{anchor}" fill="{color}" '
            f'font-weight="{weight}" font-family="{family}">{escape(str(s))}</text>')


def pipe(*pts, arrow=True):
    d = " ".join(f"{x},{y}" for x, y in pts)
    m = ' marker-end="url(#arr)"' if arrow else ""
    return f'<polyline points="{d}" fill="none" stroke="{LINE}" stroke-width="2.2"{m}/>'


def signal(*pts):
    d = " ".join(f"{x},{y}" for x, y in pts)
    return f'<polyline points="{d}" fill="none" stroke="{SIG}" stroke-width="1" stroke-dasharray="5,4"/>'


def exchanger(x, y, tag, label):
    return (f'<circle cx="{x}" cy="{y}" r="28" fill="{FILL}" stroke="{EQ}" stroke-width="2"/>'
            f'<polyline points="{x - 28},{y} {x - 14},{y - 12} {x},{y + 12} {x + 14},{y - 12} {x + 28},{y}" '
            f'fill="none" stroke="{EQ}" stroke-width="1.5"/>' + text(x + 30, y + 40, tag, 12, weight="bold")
            + text(x + 30, y + 52, label, 10, color=DIM))


def compressor(x, y, tag, label):
    return (f'<circle cx="{x}" cy="{y}" r="24" fill="{FILL}" stroke="{EQ}" stroke-width="2"/>'
            f'<polygon points="{x - 18},{y - 15} {x + 18},{y - 7} {x + 18},{y + 7} {x - 18},{y + 15}" fill="none" '
            f'stroke="{EQ}" stroke-width="1.5"/>' + text(x + 30, y - 18, tag, 12, weight="bold")
            + text(x + 30, y - 6, label, 10, color=DIM))


def valve(x, y, orient):
    if orient == "h":
        pts = f"{x - 11},{y - 8} {x + 11},{y + 8} {x + 11},{y - 8} {x - 11},{y + 8}"
        stem = f'<line x1="{x}" y1="{y}" x2="{x}" y2="{y - 14}" stroke="{EQ}"/>'
    else:
        pts = f"{x - 8},{y - 11} {x + 8},{y + 11} {x - 8},{y + 11} {x + 8},{y - 11}"
        stem = f'<line x1="{x}" y1="{y}" x2="{x + 14}" y2="{y}" stroke="{EQ}"/>'
    return f'<polygon points="{pts}" fill="{FILL}" stroke="{EQ}" stroke-width="1.6"/>' + stem


def fmt(tag, values, meta):
    v = values.get(tag)
    if v is None:
        return "—", DIM
    value, quality = v
    if quality == 2 or value != value:
        return "BAD", BAD
    return f"{value:,.{DECIMALS.get(meta[tag]['units'], 2)}f}", TXT


def bubble(kind, name, x, y, side, values, meta):
    letters, number = name.split("-")
    pv_tag = name if kind == "ind" else f"{name}.PV"
    pv, pv_c = fmt(pv_tag, values, meta)
    units = meta[pv_tag]["units"]
    stroke = BAD if pv_c == BAD else EQ
    lines = [(f"{pv} {units}", pv_c, 13, "bold")]
    if kind in ("ctl", "spd"):
        lines.append((f"SP {fmt(f'{name}.SP', values, meta)[0]}", TXT, 11, "normal"))
    if kind == "ctl":
        mode_v = values.get(f"{name}.MODE", (None, 0))[0]
        man = mode_v is not None and int(round(mode_v)) == 0
        lines.append((f"OP {fmt(f'{name}.OP', values, meta)[0]} %", TXT, 11, "normal"))
        lines.append(("MAN" if man else "AUTO", MAN if man else DIM, 10, "bold"))
        if man:
            stroke = MAN
    out = [f'<g><title>{escape(name)}: {escape(meta[pv_tag]["description"])}</title>'
           f'<circle cx="{x}" cy="{y}" r="20" fill="#fff" stroke="{stroke}" stroke-width="1.8"/>'
           f'<line x1="{x - 20}" y1="{y}" x2="{x + 20}" y2="{y}" stroke="{stroke}" stroke-width="1"/>',
           text(x, y - 5, letters, 10, "middle", weight="bold"), text(x, y + 13, number, 10, "middle")]
    w, lh = 128, 14
    hgt = lh * len(lines) + 6
    bx, by = {"r": (x + 25, y - hgt / 2), "l": (x - 25 - w, y - hgt / 2),
              "t": (x - w / 2, y - 25 - hgt), "b": (x - w / 2, y + 25)}[side]
    out.append(f'<rect x="{bx}" y="{by}" width="{w}" height="{hgt}" fill="#fafafa" stroke="#b5b5b5" rx="2"/>')
    for i, (s, c, size, wt) in enumerate(lines):
        out.append(text(bx + 5, by + 15 + i * lh, s, size, color=c, weight=wt, family="monospace"))
    out.append("</g>")
    return "".join(out)


def bubbles(instruments, values, meta):
    return "".join(bubble(k, n, x, y, side, values, meta) for k, n, x, y, side in instruments)


def valves_and_signals(instruments, valves, pos_tags, values, meta):
    """Control valves, their position readbacks and the dashed signal from the driving controller."""
    pos = {name: (x, y) for kind, name, x, y, _ in instruments}
    s = []
    for v, x, y, orient, ctl, (dx, dy) in valves:
        s.append(valve(x, y, orient))
        bx, by = pos[ctl]
        s.append(signal((bx, by - 20) if by > y else (bx, by + 20), (x, y)) if orient == "h" else
                 signal((bx - 20, by), (x + 14, y)))
        label = v
        if v in pos_tags:
            p, c = fmt(pos_tags[v], values, meta)
            label = f"{v} {p} %"
            s.append(f'<g><title>{pos_tags[v]}: valve position readback</title>'
                     + text(x + dx, y + dy, label, 10, "middle", c, family="monospace") + "</g>")
        else:
            s.append(text(x + dx, y + dy, label, 10, "middle", DIM, family="monospace"))
    return "".join(s)


def svg(w, h, heading, now_text, body):
    """Wrap a drawing: arrow marker and catalyst pattern definitions, heading and legend line."""
    defs = ('<defs><marker id="arr" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" '
            f'orient="auto-start-reverse"><path d="M0,0 L10,5 L0,10 z" fill="{LINE}"/></marker>'
            '<pattern id="cat" width="8" height="8" patternUnits="userSpaceOnUse">'
            '<circle cx="4" cy="4" r="1.3" fill="#9a9a9a"/></pattern></defs>')
    head = (text(20, 26, heading, 15, weight="bold")
            + text(20, 44, f"{now_text}   ·   magenta = bad quality   ·   amber = controller in MAN   ·   "
                           "dashed = control signal", 11, color=DIM))
    return (f'<svg viewBox="0 0 {w} {h}" width="100%" xmlns="http://www.w3.org/2000/svg" '
            f'style="background:#dcdcdc;border-radius:4px">{defs}{head}{body}</svg>')
