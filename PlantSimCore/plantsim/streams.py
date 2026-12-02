"""Coupling between units: true stream values an upstream run hands to a downstream unit (ADR 0004).

They are written to the upstream run's key/ folder, not next to the historian data: they are true values, and
giving them to agents would reveal instrument faults. Rows are one per simulated minute."""
from pathlib import Path

import pandas as pd

FILE = "site_streams.parquet"


def write(run_dir, rows):
    """rows: [{'timestamp': ..., <stream>: value, ...}] from scenario.run(..., streams=rows)."""
    pd.DataFrame(rows).to_parquet(Path(run_dir) / "key" / FILE, index=False)


def read(run_dir, start, days):
    """Streams of an upstream run, checked to cover [start, start + days). Raises ValueError otherwise."""
    path = Path(run_dir) / "key" / FILE
    if not path.exists():
        raise ValueError(f"upstream run {run_dir} has no key/{FILE}; generate it with a unit that exports streams")
    df = pd.read_parquet(path)
    start = pd.Timestamp(start)
    first, last = df.timestamp.iloc[0], df.timestamp.iloc[-1]
    need = start + pd.Timedelta(days=days) - pd.Timedelta(minutes=1)
    if first != start or last < need:
        raise ValueError(f"upstream run {run_dir} covers {first} to {last}; this scenario needs {start} to {need}. "
                         "Use the same start and at most the same number of days.")
    return df
