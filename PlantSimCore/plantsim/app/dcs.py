"""DCS overview display: every tag, grouped by process area in flow order, as HTML for st.html.

A unit supplies the layout: TOP and BOTTOM lists of (area title, items). Items: ("ctl", loop) is a controller
faceplate (PV, SP, OP, MODE); ("spd", loop) a speed controller (PV, SP); ("ind", tag) an indicator;
("row", [...]) groups items on one line.

Style follows high-performance HMI practice (ISA-101): grey background, muted equipment, colour reserved
for abnormal states (bad quality magenta, controller in MAN amber).
"""
from html import escape

BG, PANEL, EDGE, TEXT, DIM = "#d4d4d4", "#e6e6e6", "#8a8a8a", "#111111", "#555555"
BAD, MAN = "#c000c0", "#d08000"
DECIMALS = {"degC": 1, "barg": 1, "%": 1, "mol/mol": 3, "ppm": 1, "t/h": 1, "kg/h": 1, "kW": 0, "rpm": 0,
            "mol%": 2, "-": 0}


def layout_tags(top, bottom):
    """Every tag the display shows, in display order."""
    out = []

    def walk(items):
        for kind, x in items:
            if kind == "row":
                walk(x)
            elif kind == "ctl":
                out.extend(f"{x}.{s}" for s in ("PV", "SP", "OP", "MODE"))
            elif kind == "spd":
                out.extend((f"{x}.PV", f"{x}.SP"))
            else:
                out.append(x)

    for _, items in top + bottom:
        walk(items)
    return out


def _fmt(tag, values, meta):
    """(text, colour) for a tag's latest value."""
    v = values.get(tag)
    if v is None:
        return "—", DIM
    value, quality = v
    if quality == 2 or value != value:
        return "BAD", BAD
    return f"{value:,.{DECIMALS.get(meta[tag]['units'], 2)}f}", TEXT


def _indicator(tag, values, meta):
    text, colour = _fmt(tag, values, meta)
    m = meta[tag]
    border = BAD if colour == BAD else EDGE
    return (f'<div style="background:{PANEL};border:1px solid {border};border-radius:3px;padding:4px 6px;'
            f'min-width:118px;flex:1" title="{escape(m["description"])}">'
            f'<div style="font:600 11px monospace;color:{DIM}">{escape(tag)}</div>'
            f'<div style="font:10px sans-serif;color:{DIM};white-space:nowrap;overflow:hidden;'
            f'text-overflow:ellipsis">{escape(m["description"])}</div>'
            f'<div style="font:600 17px monospace;color:{colour}">{text} '
            f'<span style="font:11px sans-serif;color:{DIM}">{escape(m["units"])}</span></div></div>')


def _faceplate(loop, values, meta, with_op=True):
    pv, pv_c = _fmt(f"{loop}.PV", values, meta)
    sp, _ = _fmt(f"{loop}.SP", values, meta)
    units = meta[f"{loop}.PV"]["units"]
    desc = meta[f"{loop}.PV"]["description"]
    rows = (f'<div style="font:600 17px monospace;color:{pv_c};white-space:nowrap">PV {pv} '
            f'<span style="font:11px sans-serif;color:{DIM}">{escape(units)}</span></div>'
            f'<div style="font:12px monospace;color:{TEXT}">SP {sp}</div>')
    border = BAD if pv_c == BAD else EDGE
    if with_op:
        op_v = values.get(f"{loop}.OP", (None, 0))[0]
        mode_v = values.get(f"{loop}.MODE", (None, 0))[0]
        man = mode_v is not None and int(round(mode_v)) == 0
        mode = "—" if mode_v is None else ("MAN" if man else "AUTO")
        op = "—" if op_v is None else f"{op_v:.1f} %"
        width = 0 if op_v is None else max(0.0, min(100.0, op_v))
        if man:
            border = MAN
        rows += (f'<div style="font:12px monospace;color:{TEXT}">OP {op}</div>'
                 f'<div style="height:5px;background:#bdbdbd;margin:2px 0"><div style="height:5px;width:{width}%;'
                 f'background:#6d6d6d"></div></div>'
                 f'<div style="font:600 11px sans-serif;color:{MAN if man else DIM}">{mode}</div>')
    return (f'<div style="background:{PANEL};border:2px solid {border};border-radius:3px;padding:4px 6px;'
            f'min-width:130px;flex:1" title="{escape(desc)}">'
            f'<div style="font:600 12px monospace;color:{TEXT}">{escape(loop)}</div>'
            f'<div style="font:10px sans-serif;color:{DIM}">{escape(desc)}</div>{rows}</div>')


def _items(items, values, meta):
    parts = []
    for kind, x in items:
        if kind == "row":
            parts.append(f'<div style="display:flex;gap:6px;width:100%">{_items(x, values, meta)}</div>')
        elif kind == "ctl":
            parts.append(_faceplate(x, values, meta))
        elif kind == "spd":
            parts.append(_faceplate(x, values, meta, with_op=False))
        else:
            parts.append(_indicator(x, values, meta))
    return "".join(parts)


def _block(title, items, values, meta, grow=1):
    return (f'<div style="flex:{grow};background:{BG};border:1px solid {EDGE};border-radius:4px;padding:6px">'
            f'<div style="font:600 13px sans-serif;color:{TEXT};margin-bottom:5px">{escape(title)}</div>'
            f'<div style="display:flex;flex-wrap:wrap;gap:6px">{_items(items, values, meta)}</div></div>')


def _arrow(sym):
    return f'<div style="align-self:center;font:22px sans-serif;color:{DIM}">{sym}</div>'


def render(top, bottom, values, meta, now_text, title, link_note, foot_note, grow=None):
    """top is drawn left to right, bottom right to left. values: tag -> (value, quality);
    meta: tag -> {'description', 'units'}; link_note: text at the right between the rows (e.g.
    "↓ effluent to water cooler"); grow: area title -> relative width."""
    grow = grow or {}
    top_html = _arrow("→").join(_block(t, i, values, meta, grow.get(t, 1)) for t, i in top)
    bottom_html = _arrow("←").join(_block(t, i, values, meta, grow.get(t, 1)) for t, i in bottom)
    return (f'<div style="background:#c8c8c8;padding:8px;border-radius:4px">'
            f'<div style="font:12px sans-serif;color:{DIM};margin-bottom:6px">{escape(title)} · '
            f'{escape(now_text)} · <span style="color:{BAD}">magenta = bad quality</span> · '
            f'<span style="color:{MAN}">amber = controller in MAN</span></div>'
            f'<div style="display:flex;gap:6px;align-items:stretch">{top_html}</div>'
            f'<div style="text-align:right;font:12px sans-serif;color:{DIM};margin:4px 8px">{escape(link_note)}'
            f'</div>'
            f'<div style="display:flex;gap:6px;align-items:stretch">{bottom_html}</div>'
            f'<div style="font:12px sans-serif;color:{DIM};margin:4px 8px">{escape(foot_note)}</div></div>')
