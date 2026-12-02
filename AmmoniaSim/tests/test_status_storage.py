import pandas as pd


def test_status_tags_stored_on_change(short_run):
    long = pd.read_parquet(short_run / "historian.parquet")
    sp = long[(long.tag == "TIC-302.SP") & (long.quality == 0)]
    assert list(sp.value.round(3)) == [420.0, 423.0]
