"""Toy unit P&ID layout, laid out like a unit's app/pid.py (loaded by the site viewer by path)."""
import toyunit as T
from plantsim.app import pid


def render(values, meta, now_text):
    return pid.svg(640, 480, "TOY", now_text, pid.valves_and_signals(T.PID_INSTRUMENTS, T.PID_VALVES,
                                                                     T.PID_POS_TAGS, values, meta)
                   + pid.bubbles(T.PID_INSTRUMENTS, values, meta))
