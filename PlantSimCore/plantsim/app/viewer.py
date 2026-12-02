"""Live viewer for a unit's replay store. A unit's app/viewer.py calls main(); run it with
    streamlit run app/viewer.py -- --db runs/demo/live.sqlite
(or set the unit's DB environment variable). Reads only through the Historian client, so it sees exactly what
an agent would.
"""
import argparse
import base64
import os
import sys

import pandas as pd
import streamlit as st

from plantsim.historian import Historian


def _db_path(env_var):
    p = argparse.ArgumentParser()
    p.add_argument("--db")
    a, _ = p.parse_known_args(sys.argv[1:])
    return a.db or os.environ.get(env_var)


@st.cache_resource
def _client(p):
    return Historian(p)


def trends_view(h, tags, labels, chosen, hours):
    """Trend charts of the chosen tags over the last `hours`, latest values and operator entries."""
    now = h.now()
    st.markdown(f"**Simulated time:** {now:%Y-%m-%d %H:%M:%S} UTC")
    start = now - pd.Timedelta(hours=hours)
    cols = st.columns(2)
    for i, tag in enumerate(chosen):
        df = h.query(tag, start=start)
        with cols[i % 2]:
            st.caption(labels[tag])
            if df.empty:
                st.info("no data yet")
            else:
                st.line_chart(df.set_index("timestamp").value, height=180)   # bad points are NaN: gaps
    left, right = st.columns([3, 2])
    with left:
        st.subheader("Latest values")
        lat = h.latest().merge(tags[["tag", "description", "units"]], on="tag")
        lat["quality"] = lat.quality.map({0: "good", 1: "uncertain", 2: "bad"})
        st.dataframe(lat[["tag", "description", "value", "units", "quality", "timestamp"]],
                     hide_index=True, height=300)
    with right:
        st.subheader("Operator entries (setpoints and modes)")
        st.dataframe(h.events(start=start).sort_values("timestamp", ascending=False), hide_index=True,
                     height=300)


def main(page_title, title, env_var, pid_render, dcs_render, describe, default_trends):
    """pid_render / dcs_render: (values, meta, now_text) -> SVG / HTML string; describe: () -> markdown."""
    st.set_page_config(page_title=page_title, layout="wide")
    path = _db_path(env_var)
    if not path or not os.path.exists(path):
        st.error(f"No live store. Run `replay <run> --db <file>` and pass `-- --db <file>` or set {env_var}.")
        st.stop()

    h = _client(path)
    tags = h.tags()
    labels = {r.tag: f"{r.tag} — {r.description} ({r.units})" for r in tags.itertuples()}
    meta = tags.set_index("tag")[["description", "units"]].to_dict("index")

    st.title(title)
    with st.sidebar:
        refresh = st.toggle("Live refresh (2 s)", value=True)
        st.caption("Trends")
        chosen = st.multiselect("Tags", list(labels), default=[t for t in default_trends if t in labels],
                                format_func=lambda t: labels[t])
        hours = st.slider("Window (hours)", 1, 72, 12)

    views = ["P&ID", "DCS", "Trends", "Physics"]
    view = st.radio("View", views, horizontal=True, label_visibility="collapsed")   # only the chosen view runs

    def latest_values():
        return {r.tag: (r.value, r.quality) for r in h.latest().itertuples()}

    @st.fragment(run_every="2s" if refresh else None)
    def pid_view():
        svg = pid_render(latest_values(), meta, f"Simulated time {h.now():%Y-%m-%d %H:%M:%S} UTC")
        # st.html's sanitizer strips inline SVG, so embed it as an image
        st.html(f'<img src="data:image/svg+xml;base64,{base64.b64encode(svg.encode()).decode()}" style="width:100%">')

    @st.fragment(run_every="2s" if refresh else None)
    def dcs_view():
        st.html(dcs_render(latest_values(), meta, f"Simulated time {h.now():%Y-%m-%d %H:%M:%S} UTC"))

    @st.fragment(run_every="2s" if refresh else None)
    def trends():
        trends_view(h, tags, labels, chosen, hours)

    if view == "P&ID":
        pid_view()
    elif view == "DCS":
        dcs_view()
    elif view == "Trends":
        trends()
    else:
        st.caption("Generated from the simulator's code: the physics section is fixed text, every table comes "
                   "from the model's parameters (same content as PROCESS_DESCRIPTION.md).")
        st.markdown(describe())
