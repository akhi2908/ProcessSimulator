"""Urea plant fault types. The scenario machinery (loading, fault shapes, run, answer key) is in plantsim.scenario;
Plant.apply_faults maps these types onto the process."""

# Each fault type: default magnitude, units, root cause text, evidence tags, and the live generator's ranges (magnitude,
# onset ramp, duration; plantsim.faultgen).
FAULTS = {
    "stripper_efficiency_loss": dict(
        default=0.3, units="fraction of HP stripper decomposition per unit steam lost",
        cause="HP stripper tubes fouled / poor liquid distribution: less carbamate decomposed for the same steam, "
              "so more carbamate goes to the LP section and less gas to the HP condenser",
        evidence=["FI-301", "FI-501", "FI-401"],
        live=dict(magnitude=(0.2, 0.4), ramp_hours=(12, 36), days=(2, 4))),
    "condenser_fouling": dict(
        default=0.3, units="fraction of HP carbamate condenser UA lost",
        cause="HP carbamate condenser fouling: PIC-201 opens the steam export valve PV-401 and lowers the steam "
              "drum pressure to keep condensing; once PV-401 is fully open, synthesis pressure rises and the uncondensed "
              "gas condenses in the reactor, which runs hotter",
        evidence=["PI-401", "TI-401", "PV-401.POS", "PIC-201.OP", "PIC-201.PV", "TI-203"],
        live=dict(magnitude=(0.2, 0.35), ramp_hours=(48, 96), days=(3, 6))),
    "nh3_flowmeter_bias": dict(
        default=5.0, units="t/h bias on FIC-102.PV",
        cause="NH3 feed flowmeter FT-102 (FIC-102.PV) reading high: FIC-102 cut the real NH3 and the N/C analyzer "
              "loop AIC-201 raised its trim to hold N/C, so the NH3/CO2 ratio shown is off design",
        evidence=["FIC-102.PV", "FIC-102.SP", "AIC-201.OP"],
        live=dict(magnitude=(3, 7), ramp_hours=(1, 4), days=(1, 3))),
    "co2_compressor_capacity": dict(
        default=0.3, units="fraction of CO2 compressor capacity lost (it has 10 % margin at design)",
        cause="CO2 compressor capacity loss (fouled stages or worn internals): the guide vanes open fully, the "
              "suction header pressure rises until CO2 is vented, and urea production falls",
        evidence=["PIC-100.PV", "PIC-100.OP", "FI-103", "FI-101", "FI-702"],
        live=dict(magnitude=(0.25, 0.4), ramp_hours=(0.5, 2), days=(0.5, 1.5))),
    "biuret_excursion": dict(
        default=1.0, units="fractional increase of evaporator melt residence",
        cause="Melt held up in the evaporator (partially blocked melt outlet), so biuret forms over a longer "
              "residence; visible only in the lab biuret result",
        evidence=["AI-702"],
        live=dict(magnitude=(0.7, 1.5), ramp_hours=(3, 12), days=(1.5, 3.5))),
}

# Operator actions the live generator may make as distractors (plantsim.unit.Unit.actions): setpoint steps reverted
# after `hours`, and short spells in MAN.
ACTIONS = (
    dict(tag="FIC-301.SP", delta=(1.5, 3.5), sign=1, hours=(6, 24), note="stripper steam raised"),
    dict(tag="TIC-701.SP", delta=(0.5, 1.5), sign=0, hours=(6, 24), note="evaporator temperature setpoint changed"),
    dict(tag="PIC-201.SP", delta=(0.5, 1.0), sign=0, hours=(6, 24), note="synthesis pressure setpoint changed"),
    dict(tag="LIC-601.MODE", hours=(0.05, 0.2), note="urea solution tank level controller to MAN"),
)
