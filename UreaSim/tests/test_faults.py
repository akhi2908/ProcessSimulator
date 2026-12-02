"""Milestone 6: each fault moves its evidence tags the expected way. Six hours of normal operation, then the fault
(2 h ramp) for the rest of a day; compare the last 6 hours with the first 6."""
import numpy as np
import pandas as pd
import pytest

from plantsim.scenario import Scenario, run
from ureasim import params as P
from ureasim.plant import Plant
from ureasim.scenario import FAULTS
from ureasim.tags import NAMES
from ureasim.unit import UNIT

# fault type -> list of (tag, expected sign of change, minimum absolute change)
EXPECT = {
    "stripper_efficiency_loss": [("FI-301", +1, 5.0), ("FI-501", +1, 5.0), ("FI-401", -1, 3.0)],
    "condenser_fouling": [("PI-401", -1, 0.3), ("TI-401", -1, 2.0), ("PV-401.POS", +1, 5.0),
                          ("PIC-201.PV", +1, 2.0), ("TI-203", +1, 2.0)],
    "nh3_flowmeter_bias": [("FIC-102.PV", +1, 4.0), ("AIC-201.OP", +1, 3.0)],
    "co2_compressor_capacity": [("PIC-100.PV", +1, 0.2), ("FI-103", +1, 3.0), ("FI-101", -1, 3.0),
                                ("FI-702", -1, 3.0)],
    "biuret_excursion": [("AI-702", +1, 0.4)],
}


def _run(ftype):
    sc = Scenario(name=ftype, start=pd.Timestamp("2025-06-01", tz="UTC"), days=1.0, seed=11,
                  faults=[dict(type=ftype, start_day=0.25, end_day=1.5, ramp_hours=2)])
    times, meas, key = run(UNIT, sc)
    n6 = int(6 * 3600 / P.DT)
    return meas[:n6], meas[-n6:], key


def test_fault_table_complete():
    assert set(FAULTS) == set(EXPECT)
    for f in FAULTS.values():
        assert f["cause"] and f["units"] and set(f["evidence"]) <= set(NAMES)


@pytest.mark.parametrize("ftype", sorted(EXPECT))
def test_fault_signature(ftype):
    before, after, key = _run(ftype)
    assert np.isfinite(after[:, [i for i, n in enumerate(NAMES) if n != "AI-702"]]).all()
    k = key["faults"][0]
    assert k["type"] == ftype and k["evidence_tags"] == FAULTS[ftype]["evidence"] and k["root_cause"]
    for tag, sign, size in EXPECT[ftype]:
        j = NAMES.index(tag)
        d = np.nanmean(after[:, j]) - np.nanmean(before[:, j])        # lab tags start empty
        assert np.sign(d) == sign and abs(d) >= size, (tag, d)


def _settle(pl, hours):
    """Run, and return the mean true NH3 flow, N/C and FIC-102.SP over the last hour."""
    rows = []
    for _ in range(int(hours * 3600 / P.DT)):
        pl.step()
        rows.append((pl.proc.out["nh3_th"], pl.proc.out["nc"], pl.ctl["FIC-102"].sp))
    return np.mean(rows[-int(3600 / P.DT):], axis=0)


def test_nh3_meter_bias_is_hidden_by_the_analyzer_trim():
    """The meter reads high, so FIC-102 cuts the real NH3; AIC-201 raises the trim until the real N/C is back:
    the true NH3 flow and N/C end where they were while FIC-102.PV reads the bias higher."""
    pl = Plant(seed=2)
    nh3, nc, _ = _settle(pl, 4)
    pl.apply_faults([("nh3_flowmeter_bias", 5.0)])
    nh3_f, nc_f, sp_f = _settle(pl, 12)
    assert nh3_f == pytest.approx(nh3, rel=0.01)
    assert nc_f == pytest.approx(nc, abs=0.02)
    assert sp_f == pytest.approx(nh3 + 5.0, abs=0.5)


def test_biuret_follows_temperature_and_residence():
    from ureasim.process import biuret_wt
    tau0 = 300.0
    assert biuret_wt(P.T_EVAP, tau0, tau0) == pytest.approx(P.BIURET_WT)
    assert biuret_wt(P.T_EVAP, 2 * tau0, tau0) == pytest.approx(2 * P.BIURET_WT)
    assert 1.8 < biuret_wt(P.T_EVAP + 10, tau0, tau0) / P.BIURET_WT < 2.2     # about doubles per 10 K
