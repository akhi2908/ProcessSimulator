"""Coupling export for downstream units (PlantSimCore ADR 0004): true values, kept under key/."""
import pandas as pd

from plantsim.historian import Historian
from plantsim.streams import FILE


def test_streams_exported_under_key(short_run):
    assert not (short_run / FILE).exists()
    df = pd.read_parquet(short_run / "key" / FILE)
    assert len(df) == 6 * 60
    assert list(df.columns) == ["timestamp", "makeup_t_h", "makeup_h2_kmol_h", "makeup_n2_kmol_h", "nh3_product_t_h"]
    assert df.makeup_t_h.between(65, 77).all() and df.nh3_product_t_h.between(60, 80).all()
    assert (df.makeup_h2_kmol_h / df.makeup_n2_kmol_h).between(2.8, 3.2).all()


def test_streams_not_in_live_store(short_db):
    assert "makeup_t_h" not in set(Historian(short_db).tags().tag)
    assert b"nh3_product_t_h" not in short_db.read_bytes()
