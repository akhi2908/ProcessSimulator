"""HTTP API over a site store for the web app (ADR 0012): `plantsim serve site.sqlite`.

Reads only through the Historian client, so the app sees exactly what an agent would; the one write is
POST /api/commands, which queues a command in a live site's inbox like `plantsim set`. Times are UTC epoch ms.
"""
import importlib.util
import os
import threading
from pathlib import Path

import numpy as np
import pandas as pd
from fastapi import FastAPI, HTTPException
from fastapi.responses import HTMLResponse, PlainTextResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from .historian import Historian

SETTABLE = ("SP", "MODE", "OP")


class Command(BaseModel):
    tag: str
    value: float
    user: str
    note: str = ""


EPOCH = pd.Timestamp(0, tz="UTC")


def _ms(ts):
    """Epoch ms of a timestamp or a Series of them (whatever unit pandas stores them in)."""
    out = (ts - EPOCH) // pd.Timedelta(1, "ms")
    return out.astype("Int64") if isinstance(out, pd.Series) else int(out)      # Int64: NaT → <NA>


def _num(x):
    return None if x is None or pd.isna(x) else float(x)


def _records(df):
    """DataFrame → JSON-safe rows: timestamps as epoch ms, NaN as null."""
    df = df.copy()
    for c in df.columns:
        if pd.api.types.is_datetime64_any_dtype(df[c]):
            df[c] = _ms(df[c])
    return df.astype(object).where(df.notna(), None).to_dict("records")


def _time(ms):
    return None if ms is None else pd.Timestamp(ms, unit="ms", tz="UTC")


def thin(df, start_ms, end_ms, max_points):
    """At most about max_points points (a point before start_ms is kept as is): past that, the mean of good values per equal time bucket (buckets with no
    good value are left out, so a line joins across them)."""
    if len(df) <= max_points:
        return df
    step = max(1, (end_ms - start_ms) // max_points)
    inside = _ms(df.timestamp) >= start_ms
    head, df = df[~inside], df[inside]
    good = df[df.quality == 0]
    ts = _ms(good.timestamp)
    g = pd.DataFrame({"ts": ts, "value": good.value}).groupby((ts - start_ms) // step).mean()   # time: the points'
    out = pd.DataFrame({"timestamp": pd.to_datetime(g.ts.round().astype("int64"), unit="ms", utc=True),
                        "value": g.value.to_numpy(), "quality": 0})
    return pd.concat([head, out], ignore_index=True)


def _load_layout(app_dir, name, cache={}):
    """A unit's app/<name>.py (pid or dcs), loaded by path under a module name of its own."""
    key = (app_dir, name)
    if key not in cache:
        spec = importlib.util.spec_from_file_location(f"plantsim_api_{abs(hash(app_dir))}_{name}",
                                                      os.path.join(app_dir, f"{name}.py"))
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        cache[key] = mod
    return cache[key]


def create_app(db_path, web_dir=None):
    h = Historian(db_path)
    site = h.site()
    if site is None:
        raise ValueError(f"{db_path} is a single unit's store; the web app reads site stores")
    folder = os.path.dirname(os.path.abspath(db_path))
    units = {u["prefix"]: u for u in site["units"]}
    lock = threading.Lock()                   # one SQLite connection, used from the server's worker threads
    app = FastAPI(title="PlantSim")

    def unit(prefix):
        if prefix not in units:
            raise HTTPException(404, f"no unit {prefix}")
        return units[prefix]

    @app.get("/api/site")
    def get_site():
        with lock:
            return {"name": site["name"], "phase": h.phase(), "now": _ms(h.now()), "start": _ms(h.start()),
                    "units": [{"prefix": u["prefix"], "title": u["title"], "has_layouts": bool(u.get("app"))}
                              for u in site["units"]]}

    @app.get("/api/tags")
    def get_tags():
        with lock:
            t = h.tags()
        return _records(t[["tag", "description", "units", "range_lo", "range_hi", "instrument_class", "role", "loop"]]
                        .replace("", np.nan))

    @app.get("/api/latest")
    def get_latest():
        with lock:
            return _records(h.latest()[["tag", "value", "quality", "timestamp"]])

    @app.get("/api/query")
    def get_query(tag: str, start: int | None = None, end: int | None = None, max_points: int = 2000):
        with lock:
            now, first = _ms(h.now()), _ms(h.start())
            df = h.query(tag, start=_time(start), end=_time(end))
            if start is not None:              # the point before the window, so a line starts at its left edge
                df = pd.concat([h.before(tag, _time(start)), df], ignore_index=True)
        df = thin(df, start if start is not None else first, min(end or now, now), max(max_points, 10))
        return {"tag": tag, "points": [[int(t), _num(v), int(q)] for t, v, q in
                                       zip(_ms(df.timestamp), df.value, df.quality)]}

    @app.get("/api/events")
    def get_events(start: int | None = None, end: int | None = None):
        with lock:
            return _records(h.events(start=_time(start), end=_time(end)))

    @app.get("/api/journal")
    def get_journal(start: int | None = None, end: int | None = None):
        with lock:
            return _records(h.journal(start=_time(start), end=_time(end))) if h.phase() else []

    @app.get("/api/commands")
    def get_commands():
        from .live import commands
        with lock:
            phase = h.phase()
        return _records(commands(folder).sort_values("id", ascending=False)) if phase else []

    @app.post("/api/commands")
    def post_command(c: Command):
        from .live import submit
        with lock:
            phase, roles = h.phase(), h.tags().set_index("tag").role
        if not phase:
            raise HTTPException(409, "not a live site: setpoints can only be changed on a running site")
        if roles.get(c.tag) not in SETTABLE:
            raise HTTPException(400, f"{c.tag} is not a setpoint, mode or output tag")
        if not c.user.strip():
            raise HTTPException(400, "user is required")
        return {"id": submit(folder, c.tag, c.value, c.user.strip(), c.note), "phase": phase}

    def unit_values(prefix):
        pre = prefix + ":"
        with lock:
            lat, tags, now = h.latest(), h.tags(), h.now()
        values = {r.tag[len(pre):]: (r.value, r.quality) for r in lat.itertuples() if r.tag.startswith(pre)}
        meta = {r.tag[len(pre):]: {"description": r.description, "units": r.units}
                for r in tags.itertuples() if r.tag.startswith(pre)}
        return values, meta, f"{units[prefix]['title']} · simulated time {now:%Y-%m-%d %H:%M:%S} UTC"

    @app.get("/api/units/{prefix}/pid")
    def get_pid(prefix: str):
        u = unit(prefix)
        if not u.get("app"):
            raise HTTPException(404, f"no app folder for {prefix} in the site file")
        return Response(_load_layout(u["app"], "pid").render(*unit_values(prefix)), media_type="image/svg+xml")

    @app.get("/api/units/{prefix}/dcs", response_class=HTMLResponse)
    def get_dcs(prefix: str):
        u = unit(prefix)
        if not u.get("app"):
            raise HTTPException(404, f"no app folder for {prefix} in the site file")
        return _load_layout(u["app"], "dcs").render(*unit_values(prefix))

    @app.get("/api/units/{prefix}/physics", response_class=PlainTextResponse)
    def get_physics(prefix: str):
        return unit(prefix)["description"]

    if web_dir and (Path(web_dir) / "index.html").exists():
        app.mount("/", StaticFiles(directory=web_dir, html=True), name="web")
    return app


def default_web_dir():
    """The built front end in this repository (web/dist), if there is one."""
    d = Path(__file__).resolve().parents[2] / "web" / "dist"
    return d if d.exists() else None
