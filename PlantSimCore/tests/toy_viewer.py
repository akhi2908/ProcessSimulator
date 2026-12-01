"""Viewer script for the toy unit (run by AppTest)."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import toyunit as T  # noqa: E402
from plantsim.app import dcs, pid  # noqa: E402
from plantsim.app.viewer import main  # noqa: E402

main(page_title="Toy viewer", title="Toy tank", env_var="TOYSIM_DB",
     pid_render=lambda v, m, n: pid.svg(640, 480, "TOY", n, pid.valves_and_signals(
         T.PID_INSTRUMENTS, T.PID_VALVES, T.PID_POS_TAGS, v, m) + pid.bubbles(T.PID_INSTRUMENTS, v, m)),
     dcs_render=lambda v, m, n: dcs.render(T.DCS_TOP, T.DCS_BOTTOM, v, m, n, "Toy", "↓", "end"),
     describe=T.describe, default_trends=["LIC-1.PV", "FI-1"])
