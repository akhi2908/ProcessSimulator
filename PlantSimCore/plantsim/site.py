"""A site: several units' runs in one live store, each unit's tags prefixed ("AMM:PI-501", "UREA:FI-101"; ADR 0006).

site.yaml (paths relative to the file):
    name: Ammonia-urea site
    units:
      - {prefix: AMM, title: Ammonia synthesis loop, run: ../AmmoniaSim/runs/demo, app: ../AmmoniaSim/app}
      - {prefix: UREA, title: Urea synthesis and evaporation, run: runs/demo, app: app}
`app` (optional) is the unit's folder with dcs.py and pid.py, which the site viewer loads by path.

    plantsim site-replay site.yaml --db site.sqlite [--speed 600]
    streamlit run <plantsim>/app/site_viewer.py -- --db site.sqlite

Live mode (plantsim.live, ADR 0008): `plantsim live live.yaml --out runs/live`, `plantsim set`, `plantsim commands`.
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


def _live(a):
    import signal
    from .live import LiveSite
    stopping = []
    for sig in (signal.SIGINT, signal.SIGTERM):          # finish the scan, write and checkpoint, then exit
        signal.signal(sig, lambda *_: stopping.append(1))
    LiveSite(a.config, a.out, fresh=a.fresh, backfill_days=a.backfill_days, start=a.start, upgrade=a.upgrade,
             log=lambda m: print(m, flush=True)).run(
        until=a.until, stop=lambda: bool(stopping))


def _set(a):
    from .live import submit
    print(f"command {submit(a.out, a.tag, a.value, a.user, a.note)} queued")


def _commands(a):
    from .live import commands
    print(commands(a.out).to_string(index=False))


def _serve(a):
    import uvicorn
    from .api import create_app, default_web_dir
    web = a.web or default_web_dir()
    print(f"PlantSim on http://{a.host}:{a.port}" + ("" if web else " (API only: no built web app; see web/README.md)"))
    uvicorn.run(create_app(a.db, web), host=a.host, port=a.port, log_level="warning")


def main(argv=None):
    p = argparse.ArgumentParser(prog="plantsim", description="Site tools for plantsim units")
    sub = p.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("site-replay", help="stream several units' runs into one live SQLite store")
    r.add_argument("site", help="site.yaml")
    r.add_argument("--db", required=True)
    r.add_argument("--speed", type=float, default=600.0, help="simulated s per wall s; <= 0 loads all at once")
    r.set_defaults(func=lambda a: replay(a.site, a.db, speed=a.speed))
    lv = sub.add_parser("live", help="run a site live: backfill, catch up, then real time; resumes after a restart")
    lv.add_argument("config", help="live.yaml")
    lv.add_argument("--out", required=True, help="output folder: site.sqlite, commands.sqlite, key/, state/")
    lv.add_argument("--fresh", action="store_true", help="delete the folder's run and start again")
    lv.add_argument("--upgrade", action="store_true",
                    help="continue the folder's run with the current code and site file, keeping its history")
    lv.add_argument("--backfill-days", type=float, help="history before now on a fresh start (default: the file's)")
    lv.add_argument("--start", help="fresh start: history from this time (UTC) instead of --backfill-days")
    lv.add_argument("--until", help="stop at this time (UTC), or 'now' to stop when the backfill reaches the start")
    lv.set_defaults(func=_live)
    s = sub.add_parser("set", help="queue a setpoint, mode or output change for a live site")
    s.add_argument("out", help="the live output folder")
    s.add_argument("tag", help="e.g. UREA:TIC-701.SP, AMM:LIC-501.MODE (0 MAN, 1 AUTO), AMM:LIC-501.OP (MAN only)")
    s.add_argument("value", type=float)
    s.add_argument("--user", required=True, help="who makes the change (kept in the journal)")
    s.add_argument("--note", default="")
    s.set_defaults(func=_set)
    c = sub.add_parser("commands", help="list a live site's commands and their status")
    c.add_argument("out")
    c.set_defaults(func=_commands)
    w = sub.add_parser("serve", help="the web app (and its API) for a site store")
    w.add_argument("db", help="site.sqlite, from site-replay or live")
    w.add_argument("--host", default="127.0.0.1")
    w.add_argument("--port", type=int, default=8000)
    w.add_argument("--web", help="built front end to serve (default: the repo's web/dist)")
    w.set_defaults(func=_serve)
    a = p.parse_args(argv)
    a.func(a)
