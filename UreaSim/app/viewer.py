"""Live viewer for a ureasim replay store.

    streamlit run app/viewer.py -- --db runs/demo/live.sqlite
(or set UREASIM_DB). Reads only through the Historian client, so it sees exactly what an agent would.
"""
import dcs
import pid
from plantsim.app.viewer import main
from ureasim.describe import build

main(page_title="Urea plant viewer", title="Urea synthesis and evaporation", env_var="UREASIM_DB",
     pid_render=pid.render, dcs_render=dcs.render, describe=build,
     default_trends=["PIC-201.PV", "AIC-201.PV", "TI-203", "FI-101", "FI-702", "AI-701"])
