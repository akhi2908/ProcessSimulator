"""Tag registry: every historised tag, its instrument class and where its value comes from."""
from plantsim.tags import Tag, loop_tags

A, B, C = "NODE-A", "NODE-B", "NODE-C"   # A HP synthesis, B LP and evaporation, C feeds

TAGS = [
    # feeds
    Tag("FI-100", "CO2 from the ammonia plant", "t/h", 0, 120, "flow", "IND", node=C),
    *loop_tags("PIC-100", "CO2 compressor suction pressure", "barg", 0, 1.5, "pressure", C,
               "CO2 compressor capacity FV-101 demand"),
    Tag("FV-101.POS", "CO2 compressor capacity (guide vanes)", "%", 0, 100, "valve", "IND", node=C),
    Tag("FI-101", "Fresh CO2 to the HP stripper", "t/h", 0, 120, "flow", "IND", node=C),
    Tag("FI-103", "CO2 vented from the suction header", "t/h", 0, 120, "flow", "IND", node=C),
    Tag("FI-104", "NH3 from the ammonia plant to storage", "t/h", 0, 120, "flow", "IND", node=C),
    Tag("LI-100", "NH3 storage inventory", "%", 0, 100, "level", "IND", node=C),
    Tag("FI-105", "NH3 export from storage to ships", "t/h", 0, 1000, "flow", "IND", node=C),
    *loop_tags("FIC-102", "Fresh NH3 flow to the HP condenser", "t/h", 0, 120, "flow", C,
               "NH3 valve FV-102 demand"),
    Tag("FV-102.POS", "NH3 valve position", "%", 0, 100, "valve", "IND", node=C),
    # HP synthesis
    *loop_tags("AIC-201", "Reactor outlet N/C ratio", "mol/mol", 2.5, 3.5, "analyzer", A,
               "NH3/CO2 ratio trim (sets FIC-102.SP with FI-101)", 300),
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
    Tag("AI-702", "Urea melt biuret (lab)", "wt%", 0, 3, "lab", "IND", node=B, delay_s=5400),
]

BY_NAME = {t.name: t for t in TAGS}
NAMES = [t.name for t in TAGS]
