"""Tag registry: every historised tag, its instrument class and where its value comes from."""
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


def _loop(tag, desc_pv, units, lo, hi, cls, node, desc_out, delay_s=0.0):
    """PV, SP, OP and MODE tags for one controller."""
    return [
        Tag(f"{tag}.PV", desc_pv, units, lo, hi, cls, "PV", tag, node, delay_s),
        Tag(f"{tag}.SP", f"{desc_pv} setpoint", units, lo, hi, "status", "SP", tag, node),
        Tag(f"{tag}.OP", desc_out, "%", 0, 100, "valve", "OP", tag, node),
        Tag(f"{tag}.MODE", f"{tag} mode (0 MAN, 1 AUTO)", "-", 0, 1, "status", "MODE", tag, node),
    ]


A, B, C = "NODE-A", "NODE-B", "NODE-C"   # A converter, B separator and heat recovery, C makeup and compressors

TAGS = [
    # makeup gas
    *_loop("FIC-101", "Makeup gas flow", "t/h", 0, 120, "flow", C, "Makeup gas valve FV-101 demand"),
    Tag("AI-101", "Makeup gas H2/N2 ratio", "mol/mol", 2.5, 3.5, "analyzer", "IND", node=C, delay_s=240),
    Tag("AI-102", "Makeup gas inerts (CH4 + Ar)", "mol%", 0, 2, "analyzer", "IND", node=C, delay_s=240),
    Tag("AI-103", "Makeup gas oxygenates (CO + CO2)", "ppm", 0, 50, "analyzer", "IND", node=C, delay_s=240),
    Tag("JI-101", "Makeup gas compressor power", "kW", 0, 30000, "power", "IND", node=C),
    # recycle compressor
    Tag("SIC-201.PV", "Recycle compressor speed", "rpm", 0, 12000, "speed", "PV", "SIC-201", C),
    Tag("SIC-201.SP", "Recycle compressor speed setpoint", "rpm", 0, 12000, "status", "SP", "SIC-201", C),
    Tag("FI-201", "Converter feed flow", "t/h", 0, 600, "flow", "IND", node=C),
    Tag("PI-201", "Converter inlet pressure", "barg", 0, 300, "pressure", "IND", node=C),
    Tag("JI-201", "Recycle compressor power", "kW", 0, 5000, "power", "IND", node=C),
    # converter
    Tag("TI-300", "Converter feed (quench gas) temperature", "degC", 0, 400, "temperature", "IND", node=A),
    Tag("TI-301", "Preheater H-502 cold outlet temperature", "degC", 0, 600, "temperature", "IND", node=A),
    *_loop("TIC-301", "Bed 1 inlet temperature", "degC", 0, 600, "temperature", A, "Quench 1 valve TV-301 demand"),
    Tag("TV-301.POS", "Quench 1 valve position", "%", 0, 100, "valve", "IND", node=A),
    Tag("TI-311", "Bed 1 middle temperature", "degC", 0, 600, "temperature", "IND", node=A),
    Tag("TI-312", "Bed 1 outlet temperature", "degC", 0, 600, "temperature", "IND", node=A),
    *_loop("TIC-302", "Bed 2 inlet temperature", "degC", 0, 600, "temperature", A, "Quench 2 valve TV-302 demand"),
    Tag("TV-302.POS", "Quench 2 valve position", "%", 0, 100, "valve", "IND", node=A),
    Tag("TI-321", "Bed 2 middle temperature", "degC", 0, 600, "temperature", "IND", node=A),
    Tag("TI-322", "Bed 2 outlet temperature", "degC", 0, 600, "temperature", "IND", node=A),
    *_loop("TIC-303", "Bed 3 inlet temperature", "degC", 0, 600, "temperature", A, "Quench 3 valve TV-303 demand"),
    Tag("TV-303.POS", "Quench 3 valve position", "%", 0, 100, "valve", "IND", node=A),
    Tag("TI-331", "Bed 3 middle temperature", "degC", 0, 600, "temperature", "IND", node=A),
    Tag("TI-332", "Converter outlet temperature", "degC", 0, 600, "temperature", "IND", node=A),
    Tag("AI-301", "Converter outlet NH3", "mol%", 0, 40, "analyzer", "IND", node=A, delay_s=240),
    # heat recovery
    Tag("TI-401", "Preheater H-502 hot outlet temperature", "degC", 0, 600, "temperature", "IND", node=B),
    Tag("TI-402", "Steam generator H-501 gas outlet temperature", "degC", 0, 600, "temperature", "IND", node=B),
    Tag("FI-401", "LP steam generated in H-501", "t/h", 0, 100, "flow", "IND", node=B),
    Tag("TI-403", "Interchanger hot outlet temperature", "degC", 0, 400, "temperature", "IND", node=B),
    Tag("TI-404", "Water cooler H-583 gas outlet temperature", "degC", 0, 100, "temperature", "IND", node=B),
    Tag("TI-405", "Cooling water supply temperature", "degC", 0, 60, "temperature", "IND", node=B),
    Tag("TI-406", "Cooling water return temperature", "degC", 0, 120, "temperature", "IND", node=B),
    # separator and loop gas
    Tag("PI-501", "Separator V-502 pressure", "barg", 0, 300, "pressure", "IND", node=B),
    Tag("TI-501", "Separator V-502 temperature", "degC", 0, 100, "temperature", "IND", node=B),
    *_loop("LIC-501", "Separator V-502 level", "%", 0, 100, "level", B, "Product valve LV-501 demand"),
    Tag("LV-501.POS", "Product valve position", "%", 0, 100, "valve", "IND", node=B),
    Tag("FI-502", "Liquid ammonia product flow", "t/h", 0, 120, "flow", "IND", node=B, delay_s=30),
    *_loop("FIC-503", "Purge gas flow", "kg/h", 0, 200, "flow", B, "Purge valve FV-503 demand"),
    Tag("AI-501", "Loop gas inerts (CH4 + Ar)", "mol%", 0, 15, "analyzer", "IND", node=B, delay_s=240),
    *_loop("AIC-502", "Loop gas H2/N2 ratio", "mol/mol", 2.0, 4.5, "analyzer", B, "Makeup H2/N2 trim to front end", 240),
    Tag("AI-503", "Loop gas NH3", "mol%", 0, 20, "analyzer", "IND", node=B, delay_s=240),
]

BY_NAME = {t.name: t for t in TAGS}
NAMES = [t.name for t in TAGS]
