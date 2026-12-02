"""PI controllers (velocity form) with MAN/AUTO modes, clamped output and bumpless transfer."""
from dataclasses import dataclass

MAN, AUTO = 0, 1


@dataclass
class PI:
    tag: str            # e.g. "TIC-301"
    kc: float           # % output per engineering unit
    ti: float           # integral time, s
    direct: bool        # True: output rises when PV > SP
    sp: float
    op: float
    mode: int = AUTO
    _e_prev: float = None

    def update(self, pv, dt):
        if self.mode == MAN or pv != pv:   # MAN, or bad PV (NaN): hold output
            self._e_prev = None
            return self.op
        e = (pv - self.sp) if self.direct else (self.sp - pv)
        de = 0.0 if self._e_prev is None else e - self._e_prev
        self._e_prev = e
        self.op = min(100.0, max(0.0, self.op + self.kc * (de + dt / self.ti * e)))
        return self.op


class Valve:
    """Positioner: stem follows demand with a first-order lag; optional stiction (stick-slip deadband)."""

    def __init__(self, pos, tau=3.0):
        self.pos, self.tau, self.stiction = pos, tau, 0.0

    def update(self, demand, dt):
        if self.stiction > 0:
            if abs(demand - self.pos) > self.stiction:   # breaks free and jumps toward the demand
                self.pos += (demand - self.pos) * (1 - 0.3 * self.stiction / abs(demand - self.pos))
            return self.pos
        self.pos += (demand - self.pos) * min(1.0, dt / self.tau)
        return self.pos
