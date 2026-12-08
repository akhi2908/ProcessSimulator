# Live mode: guide for applications that use the simulator

Live mode runs the ammonia-urea site all the time, like a real plant. On a fresh start it first builds history
(default 6 months) faster than real time, ending at the moment it started, then keeps running in real time from
the same plant state. Faults, operator actions and data artifacts happen at random. Other applications read the
data, and may send setpoint changes.

The simulator works on its own: nothing here depends on any consuming application. This guide is the contract a
consumer can rely on. PlantMind is the first consumer; its request is `docs/requests/ProcessSimulator-live-mode.md`,
and notes for it are at the end. Design decisions: PlantSimCore ADR 0008 (live mode) and ADR 0009 (store and
writers).

## Run it

One environment with both plants (UreaSim's venv, plus AmmoniaSim):
```
python3 -m venv UreaSim/.venv
UreaSim/.venv/bin/pip install -e ./PlantSimCore -e ./AmmoniaSim -e "./UreaSim[test]"
cd UreaSim
.venv/bin/plantsim live sites/live.yaml --out runs/live
```
The first start builds 6 months of history (about 12 minutes), then runs in real time. Stop it with Ctrl-C or
SIGTERM: it finishes the current scan, writes and checkpoints. Run the same command again to resume.

| Option | Meaning |
|---|---|
| `--out DIR` | Output folder (below). |
| `--fresh` | Delete the folder's run and start again. Without it, a folder with a store but no checkpoint is refused. |
| `--upgrade` | Continue the folder's run with the current simulator code and site file, keeping its history (see Upgrading). |
| `--backfill-days N` | History before now on a fresh start (default: the site file's `backfill_days`, 182.5). |
| `--start TIME` | Fresh start: history from this UTC time instead (a fixed, repeatable start). |
| `--until TIME` | Stop at this UTC time. `now` stops when the backfill reaches the start moment (history only, no real time). |

See it: `streamlit run <plantsim>/app/site_viewer.py -- --db runs/live/site.sqlite` (trends, P&ID, DCS,
physics for each plant). For a live store it also shows the phase and a Setpoint change view: an operator entry
form (queues a setpoint, mode or output change of any unit, like `plantsim set`), every command's status and the
journal.

### Try it in two minutes

```bash
cd UreaSim
.venv/bin/plantsim live sites/live.yaml --out runs/try --fresh --backfill-days 1     # 1 day of history, ~10 s
# second terminal:
.venv/bin/streamlit run "$(.venv/bin/python -c 'import plantsim.app as a; print(a.__path__[0])')/site_viewer.py" -- --db runs/try/site.sqlite
```
Once the title says `live`: in the Setpoint change view choose `UREA:TIC-701.SP`, set 142, Send. The same view
shows the command applied within a scan; Trends on `UREA:TIC-701.PV` shows the evaporator following it over the
next minutes. Ctrl-C the site and start it again (without `--fresh`): it catches up and the trends have no gap.

## Output folder

| Path | What | Who uses it |
|---|---|---|
| `site.sqlite` | The store: points, latest values, tags, clock, journal. | Consumers read it (Historian client, SQL). |
| `commands.sqlite` | Setpoint inbox. | Consumers write it (`plantsim set`, `submit()`). |
| `key/answer_key.json` | Every fault, operator action and artifact so far. | Hidden: evaluation only. |
| `state/checkpoint.pkl` | Plant, generator and compression state. | The engine only. It reveals the faults: never give it out. |
| `state/code.json`, `state/last_values.json` | Fingerprint of the code the run uses; every tag's value at the last checkpoint. | The engine only (restart check, upgrades). |

## Time and phases

- Scans every 10 s of plant time. Timestamps are UTC, in milliseconds since 1970 in the store.
- A fresh start at wall time T (rounded down to the minute) simulates from T minus the backfill, as fast as it
  can (phase `backfill`, about 18 days of plant time per minute). It then catches up with the time spent backfilling
  (phase `catchup`) and runs in real time (phase `live`). After a restart it also catches up first.
- The store's `meta.now` is the time of the latest scan. Nothing after it exists. In phase `live` it is within a
  scan of the wall clock.
- The first 7 days of history (`quiet_days`) have no faults, operator actions or artifacts, so baselines can be
  learned from the start of the data.

## The store (`site.sqlite`): the data contract

SQLite in WAL mode; open it read-only (`file:...?mode=ro`). Tables:

| Table | Columns | Meaning |
|---|---|---|
| `points` | `tag, ts, value, quality` | Archived points, long format. Swinging-door compressed per tag (irregular timestamps). `quality` 0 good, 1 uncertain, 2 bad. A DCS node outage is one BAD point (value NULL), then nothing until a good point. A point is archived one scan after its time. Index on `(tag, ts)`. |
| `snapshot` | `tag, ts, value, quality` | The latest value of every tag (time `meta.now`), not yet archived, like a historian's snapshot. During an outage: NULL, quality 2. |
| `tags` | `tag, description, units, range_lo, range_hi, role, loop, dcs_node, instrument_class` | Tag dictionary. `role`: PV, SP, OP, MODE, IND. Names are unit-prefixed: `AMM:PI-501`, `UREA:FIC-102.SP`; loops and DCS nodes too (`AMM:LIC-501`, `UREA:NODE-B`); `loop` is empty for indicators. |
| `meta` | `key, value` | `start` (ms, first scan), `now` (ms, latest scan), `end` (= now), `phase` (`backfill`, `catchup`, `live`), `mode` (`live`), `site` (JSON: name and per unit `prefix, title, app, description`, the unit's PROCESS_DESCRIPTION.md). |
| `journal` | `ts, tag, previous, value, user, note` | Operator entries: setpoint, mode and output changes with who made them. Commands carry the submitting user; the simulated shift's own actions carry `operator`. An upgrade adds one entry: tag `SITE`, user `system`, `previous` and `value` NULL. |

Rules for readers:
- Read only up to `meta.now`. Rows after it can exist for a moment during a restart (they are rolled back).
- A trend up to now = the tag's `points` plus its `snapshot` row.
- Tags, units, ranges and loops are fixed for a run. Adding tags to a unit is a change consumers must handle
  (announced in the unit's CHANGELOG).
- Batch `replay` stores have the same tables, with `snapshot` and `journal` empty and no `phase`.

Python client (read-only, capped at `now()`):
```python
from plantsim.historian import Historian
h = Historian("runs/live/site.sqlite")
h.now(); h.start(); h.phase()          # clock; 'backfill' | 'catchup' | 'live'
h.tags()                               # tag dictionary, incl. instrument_class
h.query("UREA:TIC-701.PV", start=h.now() - pd.Timedelta("1h"), resample="1min")   # ends with the snapshot
h.latest()                             # snapshot of every tag
h.events()                             # SP and MODE changes from the data
h.journal()                            # operator entries with user and note
h.site()                               # site record
```

Sizes: about 110,000 points per day for the site (both plants, 129 tags), about 72 bytes each in SQLite with its
index: 6 months is about 20 million points and 1.4 GB, one year about 2.9 GB. (`UREA:FIC-102.SP`, the cascade
setpoint, changes every scan and is about 8 % of the points.)

## Sending setpoint changes

Accepted tags (the same as scenario actions): `<unit>:<loop>.SP`, `<unit>:<loop>.MODE` (0 MAN, 1 AUTO),
`<unit>:<loop>.OP` (only when the loop is in MAN), and `AMM:SIC-201.SP` (recycle compressor speed).
`UREA:FIC-102.SP` is set by the N/C cascade every scan, so a change to it does not last.

```
plantsim set runs/live UREA:TIC-701.SP 141 --user alice --note "trial"
plantsim commands runs/live              # status: pending, applied (with plant time) or rejected (with reason)
```
```python
from plantsim.live import submit, commands
cid = submit("runs/live", "AMM:TIC-302.SP", 425, user="agent-7", note="approved proposal 12")
commands("runs/live")                    # DataFrame: id, submitted_at, tag, value, user, note, status, reason, handled_at
```
Commands are applied at the next scan once the site is in phase `live` (they wait during backfill and catch-up),
appear in the journal, and change the process from that scan on. The simulated shift may later make its own
changes to the same setpoint.

## Restarts

The engine checkpoints every 10 minutes of plant time (at most every 10 wall seconds while backfilling). After a
crash or stop it loads the checkpoint, deletes anything the store holds after it, recomputes from the checkpoint
(the same data: the simulation is deterministic) and catches up to the wall clock. Commands handled after the
checkpoint are applied again at the same scan. Result: no gap, no duplicate. Two things must not change between restarts, and both are checked:
- the site file (seed, units, generator settings);
- the simulator code: `plantsim` and each unit's package (`ammsim`, `ureasim`). Its fingerprint is in
  `state/code.json`; comments and docstrings don't count, any other code change does.

A changed resume is refused. Then go back to the old site file or code, upgrade (below: the history is kept), or
start fresh (`--fresh`: a new 6-month backfill, about 12 minutes, replacing the history).

## Upgrading (new simulator code, history kept)

After installing a new simulator version, or changing the site file, run the same command once with `--upgrade`:
```
plantsim live sites/live.yaml --out runs/live --upgrade
```
Then run without it as usual. What happens (PlantSimCore ADR 0011):
- The history up to the last checkpoint is kept; anything after it is deleted (at most ~10 minutes of plant time).
- The plants restart there from normal operation with the new code, then catch up to now and run live.
- Carried over: the users' latest setpoint, mode and output entries, and the slow states a unit takes over from the
  old values (UreaSim: the NH3 storage inventory, LI-100). Not carried over: faults in progress (they end at the
  seam) and the simulated shift's pending actions.
- At the seam, controlled values may step by a few % of their span and settle within minutes. The journal marks it
  (tag `SITE`, user `system`); the key lists it under `upgrades`.
- New tags of the new version appear in the `tags` table and start at the seam; removed tags keep their history.

So an always-running site can take every simulator release without losing its history. Analytics that look for
steps should skip the minutes after a `SITE` journal entry.

## Plugging in your own storage (writer and inbox)

To write into another system (a consumer's own database), run the engine from Python with your own writer. A
writer has four methods; `SQLiteWriter` in `plantsim/live.py` is the reference:

```python
class MyWriter:
    def open(self, tags, site, start_ms, fresh): ...
        # tags: DataFrame (columns of the tags table); site: dict as meta.site; fresh: start empty, else continue
        # (and add tags new to your store and update tag details and the site record: an upgrade may bring new tags)
    def write(self, points, snapshot, journal, now_ms, phase): ...
        # one transaction. points: [(tag, ts_ms, value|None, quality)]; snapshot: same, the latest value per tag;
        # journal: [(ts_ms, tag, previous, value, user, note)]; then now = now_ms, phase = phase
    def rollback(self, after_ms): ...
        # delete points, snapshot rows and journal entries with ts > after_ms; set now = after_ms
    def close(self): ...

from plantsim.live import LiveSite
LiveSite("sites/live.yaml", "runs/live", writer=MyWriter()).run()
```
Requirements: `write` is atomic (readers see a whole block or nothing) and `rollback` really deletes, or a restart
leaves duplicates. Blocks are one hour of plant time while backfilling and one scan when live. Points arrive in
time order within a block.

Commands can come from your system too: an inbox has `pending() -> [(id, tag, value, user, note)]`,
`mark(id, status, handled_ms, reason)` and `handled_after(ms) -> [(id, handled_ms, tag, value, user, note)]`
(see `SQLiteInbox`); pass it as `LiveSite(..., inbox=MyInbox())`.

The key and the checkpoint are still written to the output folder; keep that folder away from anything under
evaluation.

## The answer key (`key/answer_key.json`)

Rewritten at every checkpoint. Not needed to use the data, and must not reach an agent being evaluated.
```
site, seed, start, end (latest checkpoint), live_from (the start moment)
units: {AMM: {faults: [...], operator_actions: [...], artifacts: {outages, stuck, spikes}}, UREA: {...}}
commands: [{time_utc, tag, value, user, note}]      applied commands
upgrades: [{time_utc, code, site_sha256}]             one per --upgrade: the seam and the code it started
```
Fault entries have the batch key's fields (`type, start_utc, end_utc, magnitude, magnitude_units,
onset_ramp_hours, root_cause, evidence_tags`), with unit-prefixed tags. `end_utc` is the planned end, so a fault
in progress already shows it. A fault running at an upgrade ends at the seam and has `cut_by_upgrade: true`.

## What happens at random (and how to change it)

Per unit, from `plantsim.faultgen` (seeded: the same site file gives the same events):

| Setting | Default | Meaning |
|---|---|---|
| `quiet_days` | 7 | No events before this day. |
| `fault_gap_days`, `fault_gap_min_days` | 4, 1 | Quiet gap after a fault ends: exponential with this mean, at least the minimum. |
| `overlap` | false | True: faults in one unit may overlap. The two units are always independent. |
| `action_gap_days` | 2 | Mean gap between distractor operator actions (setpoint steps reverted after hours, short spells in MAN). |
| `outages_per_day`, `outage_minutes` | 0.1, 20-90 | DCS node outages. |
| `stuck_per_day`, `stuck_minutes` | 0.07, 60-360 | Frozen readings. |
| `spikes_per_day` | 1 | Single-sample spikes. |
| `random` | true | False: only scripted events. |

Each fault lasts from a few hours to 6 days depending on its type, with a type-specific magnitude and onset ramp
(the `live` ranges in each unit's `scenario.py`); each plant has a fault developing about a third to a half of the
time (measured over 60 days: 33 % ammonia, 45 % urea).

Not random, but visible in long runs: transmitters are recalibrated every 60 days (a small step as their drift is
removed; PlantSimCore ADR 0010), and the urea plant exports surplus NH3 by ship when storage reaches 80 %
(`UREA:FI-105`, about one ship a month; UreaSim ADR 0014). Neither is in the answer key.

Set them in the site file for every unit (`generator:`) or per unit. A unit may also have a `script:` of exact
events in the scenario format (days from the start of the history), e.g. for a repeatable benchmark:
```yaml
units:
  - {prefix: AMM, unit: "ammsim.unit:UNIT", app: ../../AmmoniaSim/app,
     generator: {random: false},
     script: {faults: [{type: cooler_fouling, start_day: 20, end_day: 24, ramp_hours: 48, magnitude: 0.15}]}}
```

## Long runs

The engine never holds a run in memory, so years are fine: `plantsim live sites/live.yaml --out runs/long
--backfill-days 730 --until now` writes two years of history and stops (about 50 minutes, 6 GB). With `--start` the history
starts at a fixed time instead. Batch `generate` remains for 30-day scenarios and run folders.

## Notes for PlantMind

- Tag names arrive prefixed (`AMM:PI-501`), the same as PlantMind's `series_key`; no prefixing needed.
- Timestamps are real: no time shift. Per-session clocks can replay any past time, but never pass `meta.now`.
- To write TimescaleDB directly, implement the writer above in PlantMind (`ts_points` from `points`, `ts_tags`
  from `tags`, the clock from `now_ms`), and an inbox over PlantMind's approvals for setpoint changes.
- To load a finished long run instead, read `site.sqlite` (`points`, `tags`) up to `meta.now`, in chunks.
- `instrument_class` is in the store's `tags` table.
- The adapter never needs `key/` or `state/`.
- Simulator upgrades: `--upgrade` keeps the history (see Upgrading). Seams are `SITE` entries in `journal`; a
  version with new tags adds rows to `tags`, so read the tag list from the store rather than a fixed copy.
