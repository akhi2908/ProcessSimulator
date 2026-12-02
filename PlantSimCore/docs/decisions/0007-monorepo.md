# 0007: One repository (ProcessSimulator)

**Context.** With core and units versioned apart (0002, 0005), most changes needed a core release, a tag and a
pin bump in each unit, with CI in several places; and the coupled units already used each other's folders
(`../AmmoniaSim/runs/demo`).
**Decision.** PlantSimCore, AmmoniaSim and UreaSim are folders of one repo, ProcessSimulator, with their histories
kept (git filter-repo). Units depend on `plantsim>=0.3,<0.4` and install the core from the same checkout
(`pip install -e ./PlantSimCore -e ./<Unit>`); the range excludes the unrelated `plantsim` on PyPI. One CI workflow
runs the core and every unit's suites. Release tags are per package (`plantsim-vX.Y.Z`, `ureasim-vX.Y.Z`).
HistorianRCA stays a separate repo. Supersedes 0002 and 0005.
**Consequences.** A core change and its unit updates are one commit, tested together. Each folder keeps its own
package, venv, docs and ADRs.
