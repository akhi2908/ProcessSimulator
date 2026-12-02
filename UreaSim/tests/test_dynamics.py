"""Milestone 4: load-change dynamics. A 1 h ramp from design to 70 % CO2 (a usual urea-plant turndown), 11 h there,
a 1 h ramp back; and three days at design."""
import numpy as np
import pandas as pd
import pytest

from ureasim import params as P
from ureasim import process as PR
from ureasim.plant import CONTROLLERS, Plant

pytestmark = pytest.mark.slow

START = pd.Timestamp("2025-06-01", tz="UTC")
TURNDOWN = 0.70
HOURS = 22
SCHEDULE = ([0, 2, 3, 14, 15, HOURS], [1, 1, TURNDOWN, TURNDOWN, 1, 1])   # hour, load


def upstream(hours, schedule):
    h2 = PR.FRESH_CO2 * 3600 / P.CO2_PER_H2 * np.interp(np.arange(hours * 60) / 60, *schedule)
    return pd.DataFrame({"timestamp": START + pd.to_timedelta(np.arange(hours * 60), unit="min"),
                         "makeup_t_h": 71.0 * h2 / h2[0], "makeup_h2_kmol_h": h2, "makeup_n2_kmol_h": h2 / 3,
                         "nh3_product_t_h": 70.0})


def run(hours, streams=None, seed=5):
    pl = Plant(seed=seed, streams=streams)
    rows = []
    for _ in range(int(hours * 3600 / P.DT)):
        pl.step()
        o = pl.proc.out
        rows.append(dict(o, t_out=o["t_rx"][2], t_rx=None, level=None,
                         **{f"{k}.OP": c.op for k, c in pl.ctl.items()}))
    df = pd.DataFrame(rows)
    df.index = np.arange(len(df)) * P.DT / 3600
    return df


@pytest.fixture(scope="module")
def turndown():
    return run(HOURS, upstream(HOURS, SCHEDULE))


def window(df, a, b):
    return df[(df.index >= a) & (df.index < b)]


def test_stable_through_the_load_change(turndown):
    assert np.isfinite(turndown.drop(columns=["t_rx", "level"]).to_numpy(dtype=float)).all()
    for loop in CONTROLLERS:
        assert 5 < turndown[f"{loop}.OP"].min() and turndown[f"{loop}.OP"].max() < 95, loop


def test_ratio_and_temperature_held_during_the_ramps(turndown):
    """NH3 is ratioed to the CO2 flow (AIC-201 trims the ratio), so N/C barely moves; the reactor outlet stays
    near 183 degC because the uncondensed gas follows throughput."""
    assert (turndown.nc - P.NC_RATIO).abs().max() < 0.1
    assert (turndown.t_out - P.T_OUT).abs().max() < 2.0
    assert (turndown.p_syn - P.P_REACTOR).abs().max() < 2.0


def test_turndown_steady_state(turndown):
    low = window(turndown, 8, 14)
    assert low.urea_td.mean() == pytest.approx(TURNDOWN * P.UREA_T_D, rel=0.02)
    assert low.melt_wt.mean() == pytest.approx(P.MELT_WT, abs=0.05)
    assert low.nc.mean() == pytest.approx(P.NC_RATIO, abs=0.02)
    assert low.t_out.mean() == pytest.approx(P.T_OUT, abs=1.0)
    assert low.strip_dec.mean() > 0.9          # stripper steam is not ratioed to load: over-stripped at turndown


def test_urea_rate_settles_within_two_hours_of_the_ramp(turndown):
    settled = window(turndown, 5, 14).urea_td.mean()
    assert window(turndown, 5, 6).urea_td.mean() == pytest.approx(settled, rel=0.03)
    assert window(turndown, 17, 18).urea_td.mean() == pytest.approx(P.UREA_T_D, rel=0.03)


def test_returns_to_design(turndown):
    end = window(turndown, 18, HOURS)
    assert end.urea_td.mean() == pytest.approx(P.UREA_T_D, rel=0.01)
    assert end.conversion.mean() == pytest.approx(P.X_CO2_DESIGN, abs=0.005)
    assert end.t_out.mean() == pytest.approx(P.T_OUT, abs=0.5)


def test_stable_at_design_for_three_days():
    df = run(72, seed=9)
    first, last = window(df, 12, 24), window(df, 60, 72)
    for col, tol in [("urea_td", 5.0), ("t_out", 0.2), ("nc", 0.01), ("melt_wt", 0.02), ("p_syn", 0.2)]:
        assert abs(last[col].mean() - first[col].mean()) < tol, col
