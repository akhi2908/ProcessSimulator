## Process physics

All relationships below are the ones the simulator obeys. Units: temperatures in degC unless marked K,
pressures in bar (absolute in equations, barg on the tags), flows in kmol/h unless stated.

### Reaction

    N2 + 3 H2  <=>  2 NH3            exothermic, about 54 kJ per mol NH3 at 450 degC

The converter catalyst follows Temkin-Pyzhev kinetics:

    r_NH3 = 2 f / rho_cat * ( k1 * pN2 * pH2^1.5 / pNH3  -  k-1 * pNH3 / pH2^1.5 )      kmol NH3 / kg cat.h
    k1  = 1.79e4  * exp(-87 090 / R T)
    k-1 = 2.75e16 * exp(-198 464 / R T)

The forward and reverse terms balance at chemical equilibrium, so the rate law itself defines the
equilibrium constant Kp = sqrt(k1 / k-1). Equilibrium NH3 falls as temperature rises and rises with
pressure. More inerts or an H2/N2 ratio away from about 3 lower the equilibrium and the rate.
Oxygen-containing compounds (CO, CO2, H2O) in the makeup gas poison the catalyst temporarily. Activity
falls within about an hour of exposure and recovers over several hours once the gas is clean. The
first bed sees them first and is affected most.

### Converter

Three adiabatic catalyst beds in series. Cold converter feed (quench gas) is injected before each bed.
The rest of the feed is preheated against the converter effluent in the feed-effluent exchanger H-502
before entering bed 1.

- In each bed, gas heats up as it reacts (about 1.6 K per 0.1 % of feed moles converted to NH3) until
  the reaction approaches equilibrium. The bed outlet temperature therefore marks where the bed's
  adiabatic line meets the equilibrium curve.
- The catalyst holds a lot of heat compared with the gas, so temperature changes travel through each
  bed as a slow wave. A temperature wave takes about six minutes to cross all three beds.
- The preheater feeds the effluent's heat back to the inlet. This positive feedback lets the converter
  sustain itself. It also makes the converter able to **oscillate (limit cycle) or extinguish** if the
  inlet temperature, the pressure or the catalyst activity falls too far while the bed-inlet
  temperatures are not under control. An increase in bed inlet temperature first lowers the outlet
  temperature (inverse response) before raising it.
- Opening a quench valve lowers the temperature at that bed's inlet. It also sends less gas through
  the preheater.

### Loop material balance

The loop gas inventory is lumped. Pressure follows the total moles in the loop:

    d(n_i)/dt = makeup_i + nu_i * (NH3 formed) - liquid_i - purge_i            for i = H2, N2, NH3, CH4, Ar
    P = n_total * R * T_eff / V_eff

Every mole of NH3 formed removes one mole of gas, so **pressure settles where conversion balances the
makeup gas**. Anything that reduces conversion (lower activity, a poor H2/N2 ratio, warmer separator,
more inerts) raises the loop pressure at a given makeup rate. Anything that improves conversion lowers
it. Hydrogen and nitrogen are consumed at exactly 3:1, so any small error in the makeup ratio
accumulates in the loop. The loop H2/N2 ratio is held by AIC-502, which trims the front-end air.
Inerts (CH4, Ar) leave mainly dissolved in the liquid ammonia, and only a little through the purge.

### Heat recovery and separation

The converter effluent is cooled in turn by H-502 (preheating converter feed), H-501 (raising LP steam
at about 144 degC), the interchanger (heating the recycle gas that becomes the converter feed) and the
water cooler H-583. Ammonia condenses in the separator V-502. The NH3 left in the separator vapour,
and so recycled to the converter, rises with the separator temperature:

    y_NH3,vapour = K * x_NH3 * Psat_NH3(T_sep) / P

A warmer separator therefore recycles more NH3, which lowers conversion and raises pressure. The
cooling-water return temperature rises with the cooler duty, which includes the latent heat of the
condensed ammonia.

### Recycle compressor

Converter feed flow is proportional to recycle compressor speed. Its pressure rise and power rise with
the square and the cube of speed respectively.

### Instruments and historian

Each transmitter adds the lag, coloured noise, resolution and slow calibration drift of its class; it is
recalibrated every 60 days, which removes the drift (a small step in the reading).
Analyzers sample every 5 minutes, hold their value between samples and carry a sample-system delay.
Valve readbacks follow their demand within seconds unless the valve sticks. Values are stored with
swinging-door compression, so each tag has its own irregular timestamps. The record also contains
artifacts that are not process events:
- DCS node communication outages, during which every tag on the node is marked bad
- stuck readings, where a tag repeats its last value with good quality
- isolated single-sample spikes
