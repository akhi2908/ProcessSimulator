"""A site: several units' runs in one live store, each unit's tags prefixed ("AMM:PI-501", "UREA:FI-101"; ADR 0006).

site.yaml (paths relative to the file):
    name: Ammonia-urea site
    units:
      - {prefix: AMM, title: Ammonia synthesis loop, run: ../AmmoniaSim/runs/demo, app: ../AmmoniaSim/app}
      - {prefix: UREA, title: Urea synthesis and evaporation, run: runs/demo, app: app}
`app` (optional) is the unit's folder with dcs.py and pid.py, which the site viewer loads by path.

    plantsim site-replay site.yaml --db site.sqlite [--speed 600]
    streamlit run <plantsim>/app/site_viewer.py -- --db site.sqlite
"""
import argparse
import re
from pathlib import Path

import yaml

from .historian import replay_site


def load(path):
    """The site record: name, and per unit prefix, title, run and app as absolute paths."""
    path = Path(path)
    d = yaml.safe_load(path.read_text())
    units = []
    for u in d["units"]:
        if not re.fullmatch(r"[A-Z0-9]+", u["prefix"]):
            raise ValueError(f"prefix {u['prefix']!r}: use capital letters and digits")
        units.append(dict(prefix=u["prefix"], title=u["title"], run=str((path.parent / u["run"]).resolve()),
                          app=str((path.parent / u["app"]).resolve()) if u.get("app") else None))
    prefixes = [u["prefix"] for u in units]
    if len(set(prefixes)) != len(prefixes):
        raise ValueError(f"unit prefixes must be unique: {prefixes}")
    return dict(name=d["name"], units=units)


def replay(path, db_path, speed=600.0, log=print):
    """Merge the site's runs into one store. Each unit's PROCESS_DESCRIPTION.md travels with the site record; the
    answer keys (key/ folders) are never read."""
    site = load(path)
    record = dict(name=site["name"], units=[
        dict(prefix=u["prefix"], title=u["title"], app=u["app"],
             description=(Path(u["run"]) / "PROCESS_DESCRIPTION.md").read_text()) for u in site["units"]])
    replay_site([(u["prefix"], u["run"]) for u in site["units"]], db_path, speed=speed, log=log, site=record)


def main(argv=None):
    p = argparse.ArgumentParser(prog="plantsim", description="Site tools for plantsim units")
    sub = p.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("site-replay", help="stream several units' runs into one live SQLite store")
    r.add_argument("site", help="site.yaml")
    r.add_argument("--db", required=True)
    r.add_argument("--speed", type=float, default=600.0, help="simulated s per wall s; <= 0 loads all at once")
    a = p.parse_args(argv)
    replay(a.site, a.db, speed=a.speed)
