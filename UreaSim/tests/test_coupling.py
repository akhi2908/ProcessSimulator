import json
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
import yaml

from ureasim import params as P
from ureasim import process as PR
from ureasim.cli import main
from ureasim.plant import Plant

START = pd.Timestamp("2025-06-01", tz="UTC")
H2_DESIGN = PR.FRESH_CO2 * 3600 / P.CO2_PER_H2      # kmol/h makeup H2 that supplies the design CO2
NH3_IN = 70.0                                        # t/h, about AmmoniaSim's product rate
CUT = 0.93                                           # makeup cut, like the AmmoniaSim demo's 71 -> 66 t/h


def upstream(hours, cut=(4, 8)):
    t = np.arange(int(hours * 60))
    h2 = np.where((t >= cut[0] * 60) & (t < cut[1] * 60), CUT, 1.0) * H2_DESIGN
    return pd.DataFrame({"timestamp": START + pd.to_timedelta(t, unit="min"), "makeup_t_h": 71.0 * h2 / H2_DESIGN,
                         "makeup_h2_kmol_h": h2, "makeup_n2_kmol_h": h2 / 3, "nh3_product_t_h": NH3_IN})


@pytest.fixture(scope="module")
def coupled():
    pl = Plant(seed=3, streams=upstream(12))
    rows = []
    for _ in range(int(12 * 3600 / P.DT)):
        pl.step()
        rows.append(dict(pl.proc.out, level=None, t_rx=None))
    return pd.DataFrame(rows)


def hour(df, a, b):
    i = np.arange(len(df)) * P.DT / 3600
    return df[(i >= a) & (i < b)]


def test_co2_follows_the_makeup_h2(coupled):
    before, during = hour(coupled, 2, 4), hour(coupled, 6, 8)
    assert before.co2_th.mean() == pytest.approx(before.co2_avail_th.mean(), rel=0.005)
    assert during.co2_th.mean() == pytest.approx(CUT * before.co2_th.mean(), rel=0.01)
    assert coupled.co2_vent_th.max() < 0.5                         # the compressor takes all the CO2


def test_suction_pressure_held(coupled):
    assert (coupled.p_co2 - P.P_CO2_HDR).abs().max() < 0.05


def test_urea_rate_follows_the_cut_and_recovers(coupled):
    before, during, after = hour(coupled, 2, 4), hour(coupled, 7, 8), hour(coupled, 11, 12)
    assert during.nh3_th.mean() == pytest.approx(CUT * before.nh3_th.mean(), rel=0.02)   # AIC-201 trims NH3
    assert during.urea_td.mean() < 0.97 * before.urea_td.mean()
    assert after.urea_td.mean() == pytest.approx(before.urea_td.mean(), rel=0.02)


def test_nh3_surplus_accumulates_in_storage(coupled):
    gain_t = (coupled.nh3_store_pct.iloc[-1] - P.NH3_STORE_T0 / P.NH3_STORE_CAP_T * 100) / 100 * P.NH3_STORE_CAP_T
    expected = ((coupled.nh3_in_th - coupled.nh3_th) * P.DT / 3600).sum()
    assert gain_t == pytest.approx(expected, rel=0.01)
    assert gain_t > 0


def test_generate_from_an_upstream_run(tmp_path):
    up = tmp_path / "ammonia"
    (up / "key").mkdir(parents=True)
    upstream(6).to_parquet(up / "key" / "site_streams.parquet", index=False)
    (up / "key" / "answer_key.json").write_text(json.dumps({"scenario": "synthetic", "seed": 1}))
    sc = tmp_path / "coupled.yaml"
    sc.write_text(yaml.safe_dump({"name": "coupled", "start": "2025-06-01T00:00:00Z", "days": 0.25, "seed": 2,
                                  "utc_offset_hours": 3, "upstream": "ammonia"}))
    out = tmp_path / "run"
    main(["generate", str(sc), "--out", str(out)])
    key = json.loads((out / "key" / "answer_key.json").read_text())
    assert key["upstream"]["scenario"] == "synthetic" and len(key["upstream"]["streams_sha256"]) == 64
    wide = pd.read_parquet(out / "historian_60s.parquet")
    assert wide["FI-100"].iloc[5 * 60:6 * 60].mean() < 0.95 * wide["FI-100"].iloc[60:4 * 60].mean()


DEMO = Path(__file__).resolve().parents[2] / "AmmoniaSim" / "runs" / "demo"


@pytest.mark.slow
@pytest.mark.skipif(not (DEMO / "key" / "site_streams.parquet").exists(), reason="needs a local AmmoniaSim demo run")
def test_ammoniasim_demo_makeup_cut_propagates():
    from plantsim import streams as ST
    df = ST.read(DEMO, START, 16)
    pl = Plant(seed=4, streams=df)
    co2 = np.array([(pl.step(), pl.proc.out["co2_th"])[1] for _ in range(int(16 * 86400 / P.DT))])
    per_day = int(86400 / P.DT)
    base = co2[13 * per_day:14 * per_day].mean()
    cut = co2[int(14.7 * per_day):int(15.1 * per_day)].mean()
    assert cut < 0.96 * base                                   # demo: makeup 71 -> 66 t/h on days 14.5-15.2
    assert co2[int(15.6 * per_day):16 * per_day].mean() == pytest.approx(base, rel=0.01)


def test_feed_each_minute_equals_the_batch_streams():
    """Live mode (PlantSimCore ADR 0008) feeds the upstream row for the current minute instead of the whole run."""
    df = upstream(2, cut=(0.5, 1.2))
    batch, live = Plant(seed=5, streams=df), Plant(seed=5, streams=df.iloc[:1])
    per_min = int(60 / P.DT)
    for k in range(int(2 * 3600 / P.DT)):
        if k % per_min == 0:
            live.feed(df.iloc[k // per_min].to_dict())
        assert np.array_equal(batch.step(), live.step())


def test_surplus_nh3_leaves_by_ship():
    """ADR 0014: at 80 % storage a ship loads 15,000 t at 600 t/h; the inventory then refills."""
    pr = PR.Process()
    pr.nh3_store = P.NH3_SHIP_START * P.NH3_STORE_CAP_T - 100          # just below the start level
    u = PR.Inputs(nh3_in_th=NH3_IN)
    export, store = [], []
    for _ in range(int(40 * 3600 / P.DT)):                             # 40 h
        pr.step(u)
        export.append(pr.out["nh3_export_th"])
        store.append(pr.out["nh3_store_pct"])
    export = np.array(export)
    loading = export > 0
    assert set(np.unique(export)) == {0.0, P.NH3_SHIP_RATE_TH}
    assert abs(export.sum() * P.DT / 3600 - P.NH3_SHIP_PARCEL_T) <= P.NH3_SHIP_RATE_TH * P.DT / 3600
    assert loading[0] == False and loading.any() and not loading[-1]                       # noqa: E712
    assert store[-1] < 100 * P.NH3_SHIP_START - 30 and store[-1] > store[-50]              # drawn down, refilling
