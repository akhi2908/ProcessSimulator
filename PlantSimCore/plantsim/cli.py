"""Command line for any unit: generate | replay | describe. A unit's console script is make_cli(UNIT)."""
import argparse
import json
import sys
from pathlib import Path

import numpy as np

from . import historian as H
from . import streams as ST
from .scenario import Scenario, run


def generate(unit, scenario_path, out):
    sc = Scenario.load(scenario_path, unit.faults)
    out = Path(out)
    (out / "key").mkdir(parents=True, exist_ok=True)
    rows = []
    times, meas, key = run(unit, sc, progress=lambda d: print(f"  day {d:5.1f}", file=sys.stderr), streams=rows)
    if rows:
        ST.write(out, rows)
    data, bad, spikes = H.apply_artifacts(meas, times, sc, np.random.default_rng(sc.seed + 1), unit.tags)
    key["artifacts"]["spikes"] = spikes
    long = H.compress(data, bad, times, unit.tags)
    long.to_parquet(out / "historian.parquet", index=False)
    H.grid(long, times[0], times[-1] + (times[1] - times[0]), unit.tags).to_parquet(
        out / "historian_60s.parquet", index=False)
    H.tags_table(unit.tags).to_csv(out / "tags.csv", index=False)
    (out / "PROCESS_DESCRIPTION.md").write_text(unit.describe())
    (out / "key" / "answer_key.json").write_text(json.dumps(key, indent=2))
    print(f"wrote {out}: {len(long):,} stored points from {meas.size:,} samples "
          f"({meas.size / len(long):.1f}x compression); answer key in {out / 'key'}")


def make_cli(unit):
    def main(argv=None):
        p = argparse.ArgumentParser(prog=unit.name, description=f"{unit.title} historian simulator")
        sub = p.add_subparsers(dest="cmd", required=True)
        g = sub.add_parser("generate", help="simulate a scenario and write a batch dataset")
        g.add_argument("scenario")
        g.add_argument("--out", required=True)
        g.set_defaults(func=lambda a: generate(unit, a.scenario, a.out))
        r = sub.add_parser("replay", help="stream a batch dataset into a live SQLite store")
        r.add_argument("run")
        r.add_argument("--db")
        r.add_argument("--speed", type=float, default=600.0, help="simulated s per wall s; <= 0 loads all at once")
        r.set_defaults(func=lambda a: H.replay(a.run, a.db or Path(a.run) / "live.sqlite", speed=a.speed))
        d = sub.add_parser("describe", help="write PROCESS_DESCRIPTION.md")
        d.add_argument("--out", default="PROCESS_DESCRIPTION.md")
        d.set_defaults(func=lambda a: (Path(a.out).write_text(unit.describe()), print(f"wrote {a.out}")))
        a = p.parse_args(argv)
        a.func(a)

    return main
