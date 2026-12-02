"""Urea plant fault types. The scenario machinery (loading, fault shapes, run, answer key) is in plantsim.scenario;
Plant.apply_faults maps these types onto the process."""

# Each fault type: default magnitude, units, root cause text, evidence tags.
FAULTS = {
    "stripper_efficiency_loss": dict(
        default=0.3, units="fraction of HP stripper decomposition per unit steam lost",
        cause="HP stripper tubes fouled / poor liquid distribution: less carbamate decomposed for the same steam, "
              "so more carbamate goes to the LP section and less gas to the HP condenser",
        evidence=["FI-301", "FI-501", "FI-401"]),
    "condenser_fouling": dict(
        default=0.3, units="fraction of HP carbamate condenser UA lost",
        cause="HP carbamate condenser fouling: PIC-201 opens the steam export valve PV-401 and lowers the steam "
              "drum pressure to keep condensing; once PV-401 is fully open, synthesis pressure rises and the uncondensed "
              "gas condenses in the reactor, which runs hotter",
        evidence=["PI-401", "TI-401", "PV-401.POS", "PIC-201.OP", "PIC-201.PV", "TI-203"]),
    "nh3_flowmeter_bias": dict(
        default=5.0, units="t/h bias on FIC-102.PV",
        cause="NH3 feed flowmeter FT-102 (FIC-102.PV) reading high: FIC-102 cut the real NH3 and the N/C analyzer "
              "loop AIC-201 raised its trim to hold N/C, so the NH3/CO2 ratio shown is off design",
        evidence=["FIC-102.PV", "FIC-102.SP", "AIC-201.OP"]),
    "co2_compressor_capacity": dict(
        default=0.3, units="fraction of CO2 compressor capacity lost (it has 10 % margin at design)",
        cause="CO2 compressor capacity loss (fouled stages or worn internals): the guide vanes open fully, the "
              "suction header pressure rises until CO2 is vented, and urea production falls",
        evidence=["PIC-100.PV", "PIC-100.OP", "FI-103", "FI-101", "FI-702"]),
    "biuret_excursion": dict(
        default=1.0, units="fractional increase of evaporator melt residence",
        cause="Melt held up in the evaporator (partially blocked melt outlet), so biuret forms over a longer "
              "residence; visible only in the lab biuret result",
        evidence=["AI-702"]),
}
