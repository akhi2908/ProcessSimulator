"""Ammonia loop fault types. The scenario machinery (loading, fault shapes, run, answer key) is in
plantsim.scenario; Plant.apply_faults maps these types onto the process."""

# Each fault type: plant modifier it drives, default magnitude, root cause text, evidence tags, and the live
# generator's ranges (magnitude, onset ramp, duration; plantsim.faultgen).
FAULTS = {
    "oxygenate_slip": dict(
        default=15.0, units="ppm added CO + CO2",
        cause="Oxygenate (CO + CO2) slip in the makeup gas from the front end, temporarily poisoning converter "
              "bed 1 catalyst",
        evidence=["AI-103", "TI-311", "TI-312", "PI-501", "AI-301"],
        live=dict(magnitude=(8, 20), ramp_hours=(0.5, 2), days=(0.5, 1.5))),
    "cooler_fouling": dict(
        default=0.5, units="fraction of water cooler UA lost",
        cause="Cooling-water side fouling of water cooler H-583, reducing its duty so the separator runs warmer",
        evidence=["TI-404", "TI-501", "TI-405", "TI-406", "AI-503", "PI-501"],
        live=dict(magnitude=(0.08, 0.2), ramp_hours=(48, 96), days=(3, 6))),
    "valve_stiction": dict(
        default=2.0, units="% stick-slip deadband on TV-302",
        cause="Quench valve TV-302 sticking (stick-slip): stem holds while the demand moves, then jumps",
        evidence=["TV-302.POS", "TIC-302.OP", "TIC-302.PV"],
        live=dict(magnitude=(1.5, 3.0), ramp_hours=(6, 24), days=(1.5, 4))),
    "makeup_hn_upset": dict(
        default=-0.3, units="change in makeup H2/N2 ratio",
        cause="Excess process air in the front end: makeup gas H2/N2 ratio fell below target, beyond the range "
              "of the AIC-502 trim",
        evidence=["AI-101", "AIC-502.PV", "AIC-502.OP", "PI-501", "AI-301"],
        live=dict(magnitude=(-0.1, -0.05), ramp_hours=(1, 6), days=(0.3, 1.0))),
    "level_transmitter_bias": dict(
        default=8.0, units="% level bias on LIC-501.PV",
        cause="Separator level transmitter LT-501 (LIC-501.PV) drifting high, so LIC-501 lowers the real level",
        evidence=["LIC-501.PV", "LV-501.POS", "FI-502"],
        live=dict(magnitude=(5, 10), ramp_hours=(2, 12), days=(1, 4))),
}

# Operator actions the live generator may make as distractors (plantsim.unit.Unit.actions): setpoint steps reverted
# after `hours`, and short spells in MAN.
ACTIONS = (
    dict(tag="FIC-101.SP", delta=(3, 6), sign=-1, hours=(6, 18), note="makeup gas reduced (front-end rate cut)"),
    dict(tag="TIC-301.SP", delta=(1, 3), sign=0, hours=(12, 48), note="bed 1 inlet temperature setpoint changed"),
    dict(tag="TIC-302.SP", delta=(1, 3), sign=0, hours=(12, 48), note="bed 2 inlet temperature setpoint changed"),
    dict(tag="FIC-503.SP", delta=(2, 4), sign=0, hours=(12, 48), note="purge flow setpoint changed"),
    dict(tag="LIC-501.MODE", hours=(0.1, 0.4), note="separator level controller to MAN"),
)
