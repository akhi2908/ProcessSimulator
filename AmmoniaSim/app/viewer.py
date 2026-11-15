"""Live viewer for an ammsim replay store.

    streamlit run app/viewer.py -- --db runs/demo/live.sqlite
(or set AMMSIM_DB). Reads only through the Historian client, so it sees exactly what an agent would.
"""
import argparse
import base64
import os
import sys

import pandas as pd
import streamlit as st

import dcs
import pid
from ammsim.describe import build as process_description
from ammsim.historian import Historian

DEFAULT_TAGS = ["PI-501", "TIC-301.PV", "TI-312", "TI-332", "AI-301", "TI-501"]


def db_path():
    p = argparse.ArgumentParser()
    p.add_argument("--db")
    a, _ = p.parse_known_args(sys.argv[1:])
    return a.db or os.environ.get("AMMSIM_DB")


st.set_page_config(page_title="Ammonia loop viewer", layout="wide")
path = db_path()
if not path or not os.path.exists(path):
    st.error("No live store. Run `ammsim replay <run> --db <file>` and pass `-- --db <file>` or set AMMSIM_DB.")
    st.stop()


@st.cache_resource
def client(p):
    return Historian(p)


h = client(path)
tags = h.tags()
labels = {r.tag: f"{r.tag} — {r.description} ({r.units})" for r in tags.itertuples()}
meta = tags.set_index("tag")[["description", "units"]].to_dict("index")

st.title("Ammonia synthesis loop")
with st.sidebar:
    refresh = st.toggle("Live refresh (2 s)", value=True)
    st.caption("Trends")
    chosen = st.multiselect("Tags", list(labels), default=[t for t in DEFAULT_TAGS if t in labels],
                            format_func=lambda t: labels[t])
    hours = st.slider("Window (hours)", 1, 72, 12)

VIEWS = ["P&ID", "DCS", "Trends", "Physics"]
view = st.radio("View", VIEWS, horizontal=True, label_visibility="collapsed")   # only the chosen view runs


def latest_values():
    return {r.tag: (r.value, r.quality) for r in h.latest().itertuples()}


@st.fragment(run_every="2s" if refresh else None)
def pid_view():
    svg = pid.render(latest_values(), meta, f"Simulated time {h.now():%Y-%m-%d %H:%M:%S} UTC")
    # st.html's sanitizer strips inline SVG, so embed it as an image
    st.html(f'<img src="data:image/svg+xml;base64,{base64.b64encode(svg.encode()).decode()}" style="width:100%">')


@st.fragment(run_every="2s" if refresh else None)
def dcs_view():
    st.html(dcs.render(latest_values(), meta, f"Simulated time {h.now():%Y-%m-%d %H:%M:%S} UTC"))


@st.fragment(run_every="2s" if refresh else None)
def trends():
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
        st.dataframe(h.events(start=start).sort_values("timestamp", ascending=False), hide_index=True, height=300)


if view == "P&ID":
    pid_view()
elif view == "DCS":
    dcs_view()
elif view == "Trends":
    trends()
else:
    st.caption("Generated from the simulator's code: the physics section is fixed text, every table comes from "
               "the model's parameters (same content as PROCESS_DESCRIPTION.md).")
    st.markdown(process_description())
