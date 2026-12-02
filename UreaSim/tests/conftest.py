from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent


@pytest.fixture(scope="session")
def short_run(tmp_path_factory):
    """The six-hour fixture scenario generated once per test session."""
    from ureasim.cli import main
    out = tmp_path_factory.mktemp("short")
    main(["generate", str(ROOT / "tests" / "fixtures" / "short.yaml"), "--out", str(out)])
    return out


@pytest.fixture(scope="session")
def short_db(short_run):
    from plantsim.historian import replay
    db = short_run / "live.sqlite"
    replay(short_run, db, speed=0, log=lambda *_: None)
    return db
