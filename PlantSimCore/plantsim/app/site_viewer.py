"""Live viewer for a site store (several units, tags prefixed by unit; ADR 0006):

    streamlit run <plantsim>/app/site_viewer.py -- --db site.sqlite
(or set PLANTSIM_SITE_DB). P&ID, DCS and Physics show one unit at a time, chosen in the sidebar; Trends and the
latest values span every unit. Each unit's dcs.py and pid.py are loaded by path from its app folder (named in the
store's site record). Reads only through the Historian client, so it sees exactly what an agent would.

A live store (`plantsim live`, docs/live-mode.md) also gets the phase in the title, an operator entry form in the
sidebar (a setpoint, mode or output change queued in the folder's commands.sqlite, like `plantsim set`) and a
Journal view (journal entries and the status of every command).
"""
import base64
import importlib.util
import os

import streamlit as st

from plantsim.app.viewer import _client, _db_path, trends_view


@st.cache_resource
def _layout(app_dir, name):
    """A unit's app/<name>.py, loaded under a module name of its own (every unit has a dcs.py and a pid.py)."""
    spec = importlib.util.spec_from_file_location(f"site_{abs(hash(app_dir))}_{name}", os.path.join(app_dir,
                                                                                                   f"{name}.py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def main():
    st.set_page_config(page_title="Site viewer", layout="wide")
    path = _db_path("PLANTSIM_SITE_DB")
    if not path or not os.path.exists(path):
        st.error("No site store. Run `plantsim site-replay site.yaml --db <file>` and pass `-- --db <file>` or set "
                 "PLANTSIM_SITE_DB.")
        st.stop()
    h = _client(path)
    site = h.site()
    if site is None:
        st.error(f"{path} is a single unit's store; open it with that unit's viewer.")
        st.stop()
    tags = h.tags()
    labels = {r.tag: f"{r.tag} — {r.description} ({r.units})" for r in tags.itertuples()}
    meta = tags.set_index("tag")[["description", "units"]].to_dict("index")
    units = {f"{u['prefix']}: {u['title']}": u for u in site["units"]}

    phase = h.phase()                          # None for a replayed store; backfill, catchup or live for a live one
    folder = os.path.dirname(os.path.abspath(path))
    st.title(site["name"] + (f" · {phase}" if phase else ""))
    with st.sidebar:
        refresh = st.toggle("Live refresh (2 s)", value=True)
        unit = units[st.selectbox("Unit (P&ID, DCS, Physics)", list(units))]
        st.caption("Trends (any unit)")
        chosen = st.multiselect("Tags", list(labels), format_func=lambda t: labels[t])
        hours = st.slider("Window (hours)", 1, 72, 12)
    pre = unit["prefix"] + ":"
    if phase:
        with st.sidebar:                       # plain widgets, not a form: the value box follows the chosen tag
            st.caption(f"Operator entry ({unit['prefix']})")
            settable = [t for t in tags[tags.role.isin(["SP", "MODE", "OP"])].tag if t.startswith(pre)]
            tag = st.selectbox("Tag", settable, help="MODE: 0 MAN, 1 AUTO. OP only in MAN.")
            current = h.latest().set_index("tag").value.get(tag)
            value = st.number_input("Value", value=float(current) if current is not None else 0.0, format="%.2f",
                                    key=f"value_{tag}")
            user = st.text_input("User", "tester")
            note = st.text_input("Note", "")
            if st.button("Send"):
                from plantsim.live import submit
                cid = submit(folder, tag, value, user or "tester", note)
                st.success(f"Command {cid} queued: {tag} = {value:g}" + (
                    "" if phase == "live" else f"; applied once the site is live (now: {phase})"))

    def unit_values():
        """Latest values and tag metadata of the chosen unit, with its prefix removed (as its layouts expect)."""
        values = {r.tag[len(pre):]: (r.value, r.quality) for r in h.latest().itertuples() if r.tag.startswith(pre)}
        return values, {k[len(pre):]: v for k, v in meta.items() if k.startswith(pre)}

    def now_text():
        return f"{unit['title']} · simulated time {h.now():%Y-%m-%d %H:%M:%S} UTC"

    views = ["P&ID", "DCS", "Trends", "Physics"] + (["Journal"] if phase else [])
    view = st.radio("View", views, horizontal=True, label_visibility="collapsed")

    @st.fragment(run_every="2s" if refresh else None)
    def pid_view():
        svg = _layout(unit["app"], "pid").render(*unit_values(), now_text())
        st.html(f'<img src="data:image/svg+xml;base64,{base64.b64encode(svg.encode()).decode()}" style="width:100%">')

    @st.fragment(run_every="2s" if refresh else None)
    def dcs_view():
        st.html(_layout(unit["app"], "dcs").render(*unit_values(), now_text()))

    @st.fragment(run_every="2s" if refresh else None)
    def trends():
        trends_view(h, tags, labels, chosen, hours)

    @st.fragment(run_every="2s" if refresh else None)
    def journal():
        from plantsim.live import commands
        st.caption(f"Simulated time {h.now():%Y-%m-%d %H:%M:%S} UTC · phase {h.phase()}")
        st.subheader("Commands")
        st.dataframe(commands(folder).sort_values("id", ascending=False), hide_index=True)
        st.subheader("Journal (latest 200)")
        st.dataframe(h.journal().tail(200).iloc[::-1], hide_index=True)

    if view in ("P&ID", "DCS") and not unit["app"]:
        st.info(f"No app folder given for {unit['prefix']} in the site file, so no {view} layout.")
    elif view == "P&ID":
        pid_view()
    elif view == "DCS":
        dcs_view()
    elif view == "Trends":
        trends()
    elif view == "Journal":
        journal()
    else:
        st.caption(f"{unit['title']}: the run's PROCESS_DESCRIPTION.md. Tags appear here without the "
                   f"'{pre}' prefix they carry in the site store.")
        st.markdown(unit["description"])


main()
