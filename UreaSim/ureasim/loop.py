"""HP synthesis loop, steady state: reactor, HP stripper, HP scrubber, HP carbamate condenser.

Fresh CO2 enters the stripper bottom and strips the reactor effluent ([SA02] component-splitter model: all free NH3
and CO2 and the products of the decomposed carbamate go up with the CO2). The stripper gas, the scrubber liquid and the
fresh NH3 meet in the carbamate condenser, which condenses all but F_GAS of the CO2 and feeds the reactor.
The LP section (milestone 3) is a boundary here: it returns the stripper liquid's carbamate with the water that holds
the design H2O/CO2 ratio. The all-liquid reactor has no vent, so the scrubber passes the LP return through.
Flows in kmol/s; duties in W. Condenser duty counts carbamate formation only (sensible heat neglected).
"""

from . import params as P
from . import reactor as RX

ZERO = dict.fromkeys(P.COMP, 0.0)


def stripper(reactor_out, fresh_co2):
    dec = P.STRIP_EFF * reactor_out["CARB"]
    gas = {**ZERO, "NH3": reactor_out["NH3"] + 2 * dec, "CO2": reactor_out["CO2"] + dec + fresh_co2}
    liquid = {**ZERO, "CARB": reactor_out["CARB"] - dec, "UREA": reactor_out["UREA"], "H2O": reactor_out["H2O"]}
    return gas, liquid, -P.DH_CARB * 1e3 * dec / P.STRIP_DECOMP_SHARE


def scrubber(lp_return, reactor_vent=ZERO):
    return {c: lp_return[c] + reactor_vent[c] for c in P.COMP}


def condenser(*streams):
    n = {c: sum(s[c] for s in streams) for c in P.COMP}
    co2_total = n["CO2"] + n["CARB"]
    formed = n["CO2"] - RX.F_GAS * co2_total
    n["CO2"] -= formed
    n["NH3"] -= 2 * formed
    n["CARB"] += formed
    return n, -P.DH_CARB * 1e3 * formed


def solve(load=1.0, tol=1e-12, max_iter=500):
    """Converged loop at `load` x design fresh feeds (stoichiometric: NH3 = 2 CO2 = 2 x urea)."""
    feed, t_in = RX.design_feed(load)
    fresh_co2 = P.UREA_T_D * 1000 / 86400 / P.MW["UREA"] * load
    fresh_nh3 = 2 * fresh_co2
    water_lp = P.HC_RATIO * fresh_co2 / P.X_CO2_DESIGN
    for it in range(1, max_iter + 1):
        out, temps = RX.run(feed, t_in)
        gas, liquid, q_strip = stripper(out, fresh_co2)
        lp_return = {**ZERO, "CARB": liquid["CARB"], "H2O": water_lp}
        scrub = scrubber(lp_return)
        new, q_cond = condenser(gas, scrub, {**ZERO, "NH3": fresh_nh3})
        err = max(abs(new[c] - feed[c]) for c in P.COMP)
        feed = new
        if err < tol:
            break
    else:
        raise RuntimeError(f"HP loop did not converge in {max_iter} iterations (last change {err:.3g} kmol/s)")
    out, temps = RX.run(feed, t_in)
    gas, liquid, q_strip = stripper(out, fresh_co2)
    return {"reactor_feed": feed, "reactor_out": out, "reactor_temps": temps, "stripper_gas": gas,
            "stripper_liquid": liquid, "lp_return": lp_return, "scrubber_liquid": scrub, "fresh_co2": fresh_co2,
            "fresh_nh3": fresh_nh3, "q_stripper_w": q_strip, "q_condenser_w": q_cond, "iterations": it}
