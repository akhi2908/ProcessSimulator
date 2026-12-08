"""Live viewer for a unit's replay store. A unit's app/viewer.py calls main(); run it with
    streamlit run app/viewer.py -- --db runs/demo/live.sqlite
(or set the unit's DB environment variable). Reads only through the Historian client, so it sees exactly what
an agent would.
"""
import argparse
import base64
import os
import sys

import altair as alt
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


def _freeze_range(h):
    """On switching to a fixed range, start it from the live window currently shown (so it acts as a pause)."""
    end = h.now()
    start = end - pd.Timedelta(hours=st.session_state.trend_hours)
    st.session_state.update(trend_d0=start.date(), trend_t0=start.time(), trend_d1=end.date(), trend_t1=end.time())


def _utc(d, t):
    return pd.Timestamp.combine(d, t).tz_localize("UTC")


def _y_domain(tag, df, mode, rng):
    """y-axis limits for one chart: None (auto), the instrument range, or the user's own."""
    if mode == "Instrument range":
        lo, hi = rng.get(tag, (None, None))
        return [lo, hi] if pd.notna(lo) and pd.notna(hi) and hi > lo else None
    if mode == "Manual":
        if f"ylo_{tag}" not in st.session_state:          # first time: start from the data's span
            good = df.value.dropna()
            st.session_state[f"ylo_{tag}"] = float(good.min()) if len(good) else 0.0
            st.session_state[f"yhi_{tag}"] = float(good.max()) if len(good) else 1.0
        with st.popover("y range"):
            lo = st.number_input("min", key=f"ylo_{tag}")
            hi = st.number_input("max", key=f"yhi_{tag}")
        return [lo, hi] if hi > lo else None
    return None


def trends_view(h, tags, labels, chosen):
    """Trend charts of the chosen tags (live window or fixed range), latest values and operator entries."""
    now = h.now()
    st.markdown(f"**Simulated time:** {now:%Y-%m-%d %H:%M:%S} UTC")
    st.session_state.setdefault("trend_hours", 12)
    c_mode, c_win, c_y = st.columns([1, 3, 2])
    mode = c_mode.radio("Window", ["Live", "Fixed range"], key="trend_mode", on_change=_freeze_range, args=(h,),
                        help="Fixed range stops the charts moving; it starts from the window shown.")
    with c_win:
        if mode == "Live":
            hours = st.slider("Last (hours)", 1, 72, key="trend_hours")
            start, end = now - pd.Timedelta(hours=hours), now
        else:
            a, b, c, d = st.columns(4)
            start = _utc(a.date_input("Start (UTC)", key="trend_d0"), b.time_input("time", key="trend_t0", step=60))
            end = _utc(c.date_input("End (UTC)", key="trend_d1"), d.time_input("time ", key="trend_t1", step=60))
            if end <= start:
                st.warning("End must be after start.")
                return
    yscale = c_y.radio("Y axis", ["Auto", "Instrument range", "Manual"], key="trend_y", horizontal=True)

    rng = {r.tag: (r.range_lo, r.range_hi) for r in tags.itertuples()}
    units = tags.set_index("tag").units.to_dict()
    frames = []
    cols = st.columns(2)
    for i, tag in enumerate(chosen):
        df = h.query(tag, start=start, end=end)
        frames.append(df.assign(tag=tag))
        with cols[i % 2]:
            st.caption(labels[tag])
            if df.empty:
                st.info("no data in this window")
                continue
            dom = _y_domain(tag, df, yscale, rng)
            y = alt.Y("value:Q", title=units.get(tag) or "value",
                      scale=alt.Scale(domain=dom, clamp=True) if dom else alt.Scale(zero=False))
            chart = alt.Chart(df).mark_line().encode(          # bad points are NaN: gaps
                x=alt.X("timestamp:T", title="simulated time (UTC)", scale=alt.Scale(domain=[start, end])), y=y,
                tooltip=[alt.Tooltip("timestamp:T", format="%Y-%m-%d %H:%M:%S"), "value:Q", "quality:Q"])
            st.altair_chart(chart.properties(height=180), width="stretch")
    if frames:
        out = pd.concat(frames)[["timestamp", "tag", "value", "quality"]]
        st.download_button("Download CSV", out.to_csv(index=False), on_click="ignore", mime="text/csv",
                           file_name=f"trends_{start:%Y%m%dT%H%M}_{end:%Y%m%dT%H%M}.csv")
    left, right = st.columns([3, 2])
    with left:
        st.subheader("Latest values")
        lat = h.latest().merge(tags[["tag", "description", "units"]], on="tag")
        lat["quality"] = lat.quality.map({0: "good", 1: "uncertain", 2: "bad"})
        st.dataframe(lat[["tag", "description", "value", "units", "quality", "timestamp"]],
                     hide_index=True, height=300)
    with right:
        st.subheader("Operator entries (setpoints and modes)")
        st.dataframe(h.events(start=start, end=end).sort_values("timestamp", ascending=False), hide_index=True,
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
        trends_view(h, tags, labels, chosen)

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
