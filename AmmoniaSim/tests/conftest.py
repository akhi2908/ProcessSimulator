import json
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parent.parent
REF = Path(__file__).resolve().parent / "reference"


def pytest_addoption(parser):
    parser.addoption("--update-golden", action="store_true", help="rewrite tests/reference/golden_6h.json")


@pytest.fixture
def update_golden(request):
    return request.config.getoption("--update-golden")


def ref(name):
    return yaml.safe_load(open(REF / name))


@pytest.fixture(scope="session")
def short_run(tmp_path_factory):
    """The six-hour fixture scenario generated once per test session."""
    from ammsim.cli import main
    out = tmp_path_factory.mktemp("short")
    main(["generate", str(ROOT / "tests" / "fixtures" / "short.yaml"), "--out", str(out)])
    return out


@pytest.fixture(scope="session")
def short_db(short_run):
    from plantsim.historian import replay
    db = short_run / "live.sqlite"
    replay(short_run, db, speed=0, log=lambda *_: None)
    return db
