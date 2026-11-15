import time
from pathlib import Path

import pytest

from ammsim.cli import main

ROOT = Path(__file__).resolve().parent.parent


@pytest.mark.slow
def test_30_day_generate_under_10_min(tmp_path):
    t0 = time.monotonic()
    main(["generate", str(ROOT / "scenarios" / "demo.yaml"), "--out", str(tmp_path / "demo")])
    assert time.monotonic() - t0 < 600
