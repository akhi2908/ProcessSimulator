"""Tag definition shared by every unit. Each unit keeps its own TAGS list built from these."""
from dataclasses import dataclass


@dataclass(frozen=True)
class Tag:
    name: str
    desc: str
    units: str
    lo: float
    hi: float
    cls: str          # instrument class (see instruments.CLASSES)
    role: str         # PV, SP, OP, MODE, IND
    loop: str = ""
    node: str = "NODE-A"
    delay_s: float = 0.0   # transport / sample-system delay
    deadband_pct: float = None  # historian compression deadband, % of span (None = class default)

    @property
    def span(self):
        return self.hi - self.lo


def loop_tags(tag, desc_pv, units, lo, hi, cls, node, desc_out, delay_s=0.0):
    """PV, SP, OP and MODE tags for one controller."""
    return [
        Tag(f"{tag}.PV", desc_pv, units, lo, hi, cls, "PV", tag, node, delay_s),
        Tag(f"{tag}.SP", f"{desc_pv} setpoint", units, lo, hi, "status", "SP", tag, node),
        Tag(f"{tag}.OP", desc_out, "%", 0, 100, "valve", "OP", tag, node),
        Tag(f"{tag}.MODE", f"{tag} mode (0 MAN, 1 AUTO)", "-", 0, 1, "status", "MODE", tag, node),
    ]
