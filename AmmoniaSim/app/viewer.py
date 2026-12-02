"""Live viewer for an ammsim replay store.

    streamlit run app/viewer.py -- --db runs/demo/live.sqlite
(or set AMMSIM_DB). Reads only through the Historian client, so it sees exactly what an agent would.
"""
import dcs
import pid
from ammsim.describe import build
from plantsim.app.viewer import main

main(page_title="Ammonia loop viewer", title="Ammonia synthesis loop", env_var="AMMSIM_DB",
     pid_render=pid.render, dcs_render=dcs.render, describe=build,
     default_trends=["PI-501", "TIC-301.PV", "TI-312", "TI-332", "AI-301", "TI-501"])
