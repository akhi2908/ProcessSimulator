"""ammsim command line: generate | replay | describe."""
import argparse
import json
import sys
from pathlib import Path

import numpy as np


def cmd_generate(a):
    from . import historian as H
    from .describe import build
    from .scenario import Scenario, run

    sc = Scenario.load(a.scenario)
    out = Path(a.out)
    (out / "key").mkdir(parents=True, exist_ok=True)
    times, meas, key = run(sc, progress=lambda d: print(f"  day {d:5.1f}", file=sys.stderr))
    data, bad, spikes = H.apply_artifacts(meas, times, sc, np.random.default_rng(sc.seed + 1))
    key["artifacts"]["spikes"] = spikes
    long = H.compress(data, bad, times)
    long.to_parquet(out / "historian.parquet", index=False)
    H.grid(long, times[0], times[-1] + (times[1] - times[0])).to_parquet(out / "historian_60s.parquet", index=False)
    H.tags_table().to_csv(out / "tags.csv", index=False)
    (out / "PROCESS_DESCRIPTION.md").write_text(build())
    (out / "key" / "answer_key.json").write_text(json.dumps(key, indent=2))
    print(f"wrote {out}: {len(long):,} stored points from {meas.size:,} samples "
          f"({meas.size / len(long):.1f}x compression); answer key in {out / 'key'}")


def cmd_replay(a):
    from .historian import replay

    replay(a.run, a.db or Path(a.run) / "live.sqlite", speed=a.speed)


def cmd_describe(a):
    from .describe import build

    Path(a.out).write_text(build())
    print(f"wrote {a.out}")


def main(argv=None):
    p = argparse.ArgumentParser(prog="ammsim", description="Ammonia synthesis loop historian simulator")
    sub = p.add_subparsers(dest="cmd", required=True)
    g = sub.add_parser("generate", help="simulate a scenario and write a batch dataset")
    g.add_argument("scenario")
    g.add_argument("--out", required=True)
    g.set_defaults(func=cmd_generate)
    r = sub.add_parser("replay", help="stream a batch dataset into a live SQLite store")
    r.add_argument("run")
    r.add_argument("--db")
    r.add_argument("--speed", type=float, default=600.0, help="simulated s per wall s; <= 0 loads all at once")
    r.set_defaults(func=cmd_replay)
    d = sub.add_parser("describe", help="write PROCESS_DESCRIPTION.md")
    d.add_argument("--out", default="PROCESS_DESCRIPTION.md")
    d.set_defaults(func=cmd_describe)
    a = p.parse_args(argv)
    a.func(a)


if __name__ == "__main__":
    main()
