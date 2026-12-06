# 0011: Upgrading a live site keeps its history

**Context.** A resume with changed simulator code is refused (the checkpoint is the old code's plant state), and a
fresh start replaces the history. PlantMind runs analytics on a site's history, so an upgrade must keep it.
**Decision.** `plantsim live --upgrade` (`LiveSite(upgrade=True)`) continues the folder's run with the current code
and site file. The store is cut back to the old key's end (the last checkpoint); the plants restart there from
normal operation (seeds derived from the seam scan, generators quiet before it), with the users' latest setpoint,
mode and output entries applied again and `resume_from(values)` (optional on a Plant) given every tag's last value
from `state/last_values.json`, which any code version can read, so slow states such as UreaSim's NH3 inventory carry
over. The key keeps its entries: faults running at the seam end there (`cut_by_upgrade`); `upgrades` lists each
seam. The journal gets a `SITE` entry by `system` at the seam. `open(fresh=False)` adds new tags and updates the site.
**Consequences.** History is kept across upgrades, with one seam per upgrade: controlled values may step by a few %
of span and settle within minutes; distractor actions in progress are dropped. Consumers find seams in the journal.
A store written before `last_values.json` existed (before this change) upgrades without the carry-over.
