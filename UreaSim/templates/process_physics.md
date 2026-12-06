## Process physics

All relationships below are the ones the simulator obeys. Units: temperatures in degC unless marked K,
pressures in bar (absolute in equations, barg on the tags; the evaporator in mbar absolute), flows in t/h on the
tags.

### Reactions

    2 NH3 + CO2  ->   NH2COONH4 (ammonium carbamate)     exothermic, 117 kJ per mol, fast and complete
    NH2COONH4   <=>  CO(NH2)2 (urea) + H2O               endothermic, 15.5 kJ per mol, slow, equilibrium-limited

Carbamate forms as fast as NH3 and CO2 meet in the liquid, and its heat drives the reactor. Dehydration of
carbamate to urea is the slow step. In each reactor stage its rate is

    r = k2(T) * N * ( x_carb - x_urea * x_water / K(T) )        kmol/s
    k2 = Arrhenius, activation energy 60 kJ/mol;   K = van 't Hoff, 15.5 kJ/mol

where N is the stage's liquid holdup and x are mole fractions. Equilibrium CO2 conversion rises with the NH3/CO2
(N/C) ratio and with temperature, and falls as water (H/C) rises. Biuret, a by-product, forms from urea in hot
melt (see Evaporation).

### HP synthesis loop (about 140 bar)

**Reactor.** Three adiabatic stirred stages in series with a total residence of about 25 minutes. The feed
arrives from the HP carbamate condenser at about 166 degC with part of the CO2 still uncondensed. That gas
condenses as carbamate in the bottom stage, which therefore runs hottest (about 187 degC). Dehydration absorbs heat
up the reactor, so the outlet runs at about 183 degC. CO2 conversion is about 60 % at the design N/C of 2.95.
More uncondensed gas reaching the reactor makes it hotter.

**N/C control.** The reactor outlet N/C is analysed (AIC-201, sample-system delay). Fresh NH3 is ratioed to the
measured CO2 flow: the NH3 flow controller FIC-102 takes its setpoint from the design NH3/CO2 ratio times the CO2
flow, multiplied by the AIC-201 output (50 % = design ratio). AIC-201 therefore trims the ratio slowly, and a
load change moves NH3 with CO2 at once.

**HP stripper.** Fresh CO2 enters the stripper bottom and strips the reactor effluent, heated by HP steam
(FIC-301). The carbamate decomposed is proportional to the steam duty, about 0.75 of the steam heat going into
decomposition at 117 kJ/mol, up to 98 % of the carbamate. Free NH3 and CO2 leave with the stripping gas to the
condenser; urea, water and undecomposed carbamate leave as stripper bottoms on level control (LIC-301). Steam is a
fixed flow, not ratioed to load, so the stripper decomposes a larger share at lower load.

**HP carbamate condenser and steam drum.** The stripper gas, fresh NH3 and the carbamate recycle (through the HP
scrubber) meet in the condenser, where carbamate forms and its heat raises LP steam in a drum:

    condensed = UA * ( T_cond - T_drum ) / 117 kJ/mol
    T_cond = 166 + 1.0 * ( P_syn - 140 )                 degC, rises about 1 K per bar
    T_drum = saturation temperature at the drum pressure (about 146 degC at 4.5 bar a)

The CO2 that does not condense fills the HP gas space and is carried with the liquid to the reactor at a rate
proportional to synthesis pressure and to the throughput. Synthesis pressure settles where condensation plus the
gas carried to the reactor equals the gas arriving. PIC-201 holds synthesis pressure with the drum's steam export
valve PV-401: opening it lowers the drum pressure and temperature, so more carbamate condenses and synthesis
pressure falls. A condenser that transfers less heat needs a colder drum for the same duty. With PV-401 fully open
the synthesis pressure rises and more of the gas condenses in the reactor.

### LP recirculation

The stripper bottoms are let down to about 4 bar, where all remaining carbamate decomposes. The gas is condensed
with process water (FIC-502) into the carbamate tank (LIC-501) and pumped back to the HP section as carbamate
recycle (FI-501). More carbamate leaving the stripper means a larger recycle. The urea solution (urea and water)
goes to the urea solution tank (LIC-601) and from there to evaporation.

### Evaporation

One vacuum evaporator concentrates the urea solution to a melt of 99.7 wt% urea at 140 degC and about 37 mbar a.
Water left in the melt follows Raoult's law for an ideal urea-water mixture:

    x_water = P_evap / Psat_water(T_evap)

so a higher melt temperature or a deeper vacuum gives a drier melt. TIC-701 holds the melt temperature with LP
steam; PIC-701 holds the evaporator pressure with the vacuum system. Biuret in the melt is about 0.8 wt% at design.
It is proportional to the melt's residence in the evaporator and roughly doubles for every 10 K hotter. Biuret is
measured only in the laboratory (AI-702).

### Feeds

**CO2** comes from the ammonia plant's front end. Steam reforming and shift give one CO2 per four H2
(CH4 + 2 H2O -> CO2 + 4 H2), so the CO2 arriving is 0.25 mol per mol of makeup H2 the ammonia loop receives. It
enters a compressor suction header. The compressor's mass flow is proportional to its suction pressure and to its
guide-vane opening, up to its maximum capacity (10 % above design). PIC-100 holds the suction pressure with the
guide vanes, so the compressor takes whatever CO2 arrives. Above 1.8 bar a the header vents (FI-103).

**NH3** from the ammonia plant runs into storage (FI-104, LI-100); the urea plant draws its NH3 from storage. When
the ammonia plant makes more NH3 than the urea plant uses, storage fills. Surplus NH3 is exported by ship (FI-105):
when storage reaches 80 % a ship loads 15,000 t at 600 t/h (about 25 hours), so the inventory falls steeply and
then rises slowly again.

### Instruments and historian

Each transmitter adds the lag, coloured noise, resolution and slow calibration drift of its class; it is
recalibrated every 60 days, which removes the drift (a small step in the reading).
Analyzers sample every 5 minutes, hold their value between samples and carry a sample-system delay.
Laboratory results arrive every 6 hours, 1.5 hours after sampling. Valve readbacks follow their demand within
seconds. Values are stored with swinging-door compression, so each tag has its own irregular timestamps. The
record also contains artifacts that are not process events:
- DCS node communication outages, during which every tag on the node is marked bad
- stuck readings, where a tag repeats its last value with good quality
- isolated single-sample spikes
