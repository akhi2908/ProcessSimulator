"""Tag registry: every historised tag, its instrument class and where its value comes from."""
from plantsim.tags import Tag, loop_tags

A, B, C = "NODE-A", "NODE-B", "NODE-C"   # A HP synthesis, B LP and evaporation, C feeds

TAGS = [
    # feeds
    *loop_tags("FIC-101", "Fresh CO2 flow to the HP stripper", "t/h", 0, 120, "flow", C, "CO2 valve FV-101 demand"),
    Tag("FV-101.POS", "CO2 valve position", "%", 0, 100, "valve", "IND", node=C),
    Tag("FI-102", "Fresh NH3 flow to the HP condenser", "t/h", 0, 120, "flow", "IND", node=C),
    Tag("FV-102.POS", "NH3 valve position", "%", 0, 100, "valve", "IND", node=C),
    # HP synthesis
    *loop_tags("AIC-201", "Reactor outlet N/C ratio", "mol/mol", 2.5, 3.5, "analyzer", A,
               "NH3 valve FV-102 demand", 300),
    *loop_tags("PIC-201", "Synthesis pressure", "barg", 100, 180, "pressure", A,
               "Condenser steam export valve PV-401 demand"),
    Tag("PV-401.POS", "Condenser steam export valve position", "%", 0, 100, "valve", "IND", node=A),
    Tag("TI-200", "Reactor inlet (condenser outlet) temperature", "degC", 0, 250, "temperature", "IND", node=A),
    Tag("TI-201", "Reactor bottom section temperature", "degC", 0, 250, "temperature", "IND", node=A),
    Tag("TI-202", "Reactor middle section temperature", "degC", 0, 250, "temperature", "IND", node=A),
    Tag("TI-203", "Reactor top (outlet) temperature", "degC", 0, 250, "temperature", "IND", node=A),
    Tag("PI-401", "Condenser steam drum pressure", "barg", 0, 8, "pressure", "IND", node=A),
    Tag("TI-401", "Condenser steam drum temperature", "degC", 0, 200, "temperature", "IND", node=A),
    Tag("FI-401", "LP steam export from the condenser drum", "t/h", 0, 250, "flow", "IND", node=A),
    *loop_tags("FIC-301", "HP steam to the stripper", "t/h", 0, 150, "flow", A, "Stripper steam valve FV-301 demand"),
    *loop_tags("LIC-301", "Stripper bottom level", "%", 0, 100, "level", A, "Stripper bottoms valve LV-301 demand"),
    Tag("FI-301", "Stripper bottoms to LP section", "t/h", 0, 300, "flow", "IND", node=A),
    # LP recirculation and evaporation
    *loop_tags("LIC-501", "Carbamate tank level", "%", 0, 100, "level", B, "Carbamate pump LV-501 demand"),
    Tag("FI-501", "Carbamate recycle to the HP scrubber", "t/h", 0, 150, "flow", "IND", node=B),
    *loop_tags("FIC-502", "Process water to the LP carbamate condenser", "t/h", 0, 60, "flow", B,
               "Process water valve FV-502 demand"),
    *loop_tags("LIC-601", "Urea solution tank level", "%", 0, 100, "level", B, "Evaporator feed valve LV-601 demand"),
    Tag("FI-601", "Urea solution to the evaporator", "t/h", 0, 250, "flow", "IND", node=B),
    *loop_tags("TIC-701", "Evaporator melt temperature", "degC", 100, 180, "temperature", B,
               "Evaporator steam valve TV-701 demand"),
    *loop_tags("PIC-701", "Evaporator pressure", "mbar a", 0, 200, "pressure", B, "Vacuum valve PV-701 demand"),
    Tag("FI-701", "LP steam to the evaporator", "t/h", 0, 100, "flow", "IND", node=B),
    Tag("FI-702", "Urea melt to finishing", "t/h", 0, 150, "flow", "IND", node=B),
    Tag("AI-701", "Urea melt concentration", "wt%", 95, 100, "analyzer", "IND", node=B, delay_s=120),
]

BY_NAME = {t.name: t for t in TAGS}
NAMES = [t.name for t in TAGS]
