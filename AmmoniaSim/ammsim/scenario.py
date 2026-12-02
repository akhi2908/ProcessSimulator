"""Ammonia loop fault types. The scenario machinery (loading, fault shapes, run, answer key) is in
plantsim.scenario; Plant.apply_faults maps these types onto the process."""

# Each fault type: plant modifier it drives, default magnitude, root cause text, evidence tags.
FAULTS = {
    "oxygenate_slip": dict(
        default=15.0, units="ppm added CO + CO2",
        cause="Oxygenate (CO + CO2) slip in the makeup gas from the front end, temporarily poisoning converter "
              "bed 1 catalyst",
        evidence=["AI-103", "TI-311", "TI-312", "PI-501", "AI-301"]),
    "cooler_fouling": dict(
        default=0.5, units="fraction of water cooler UA lost",
        cause="Cooling-water side fouling of water cooler H-583, reducing its duty so the separator runs warmer",
        evidence=["TI-404", "TI-501", "TI-405", "TI-406", "AI-503", "PI-501"]),
    "valve_stiction": dict(
        default=2.0, units="% stick-slip deadband on TV-302",
        cause="Quench valve TV-302 sticking (stick-slip): stem holds while the demand moves, then jumps",
        evidence=["TV-302.POS", "TIC-302.OP", "TIC-302.PV"]),
    "makeup_hn_upset": dict(
        default=-0.3, units="change in makeup H2/N2 ratio",
        cause="Excess process air in the front end: makeup gas H2/N2 ratio fell below target, beyond the range "
              "of the AIC-502 trim",
        evidence=["AI-101", "AIC-502.PV", "AIC-502.OP", "PI-501", "AI-301"]),
    "level_transmitter_bias": dict(
        default=8.0, units="% level bias on LIC-501.PV",
        cause="Separator level transmitter LT-501 (LIC-501.PV) drifting high, so LIC-501 lowers the real level",
        evidence=["LIC-501.PV", "LV-501.POS", "FI-502"]),
}
