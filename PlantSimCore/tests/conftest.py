import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent))
FIX = Path(__file__).parent / "fixtures"


@pytest.fixture(scope="session")
def toy_run(tmp_path_factory):
    """The six-hour toy scenario generated once per test session."""
    from plantsim.cli import make_cli
    from toyunit import UNIT
    out = tmp_path_factory.mktemp("toy")
    make_cli(UNIT)(["generate", str(FIX / "toy.yaml"), "--out", str(out)])
    return out


@pytest.fixture(scope="session")
def toy_db(toy_run):
    from plantsim.historian import replay
    db = toy_run / "live.sqlite"
    replay(toy_run, db, speed=0, log=lambda *_: None)
    return db
