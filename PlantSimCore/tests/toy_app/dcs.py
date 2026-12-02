"""Toy unit DCS layout, laid out like a unit's app/dcs.py (loaded by the site viewer by path)."""
import toyunit as T
from plantsim.app import dcs


def render(values, meta, now_text):
    return dcs.render(T.DCS_TOP, T.DCS_BOTTOM, values, meta, now_text, "Toy", "↓", "end")
