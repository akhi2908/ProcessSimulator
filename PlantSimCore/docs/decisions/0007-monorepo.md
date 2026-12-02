# 0007: One repository (ProcessSimulator)

**Context.** Core and units lived in sibling repos (0002) with units pinning core tags (0005). Most changes crossed
repos (core release, tag, pin bump in each unit, CI in two places), and the coupled units already depended on each
other's folders (`../AmmoniaSim/runs/demo`).
**Decision.** PlantSimCore, AmmoniaSim and UreaSim are folders of one repo, ProcessSimulator, with their histories
kept (git filter-repo). Units depend on `plantsim>=0.3,<0.4` and install the core from the same checkout
(`pip install -e ./PlantSimCore -e ./<Unit>`); the range excludes the unrelated `plantsim` on PyPI. One CI workflow
runs the core and every unit's suites. Release tags are per package (`plantsim-vX.Y.Z`, `ureasim-vX.Y.Z`).
HistorianRCA stays a separate repo. Supersedes 0002 and 0005.
**Consequences.** A core change and its unit updates are one commit, tested together. The old repos are archived
with a pointer here; their `vX.Y.Z` tags still install for anyone pinned to them.
