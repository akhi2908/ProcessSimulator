# 0002: Separate repos, editable installs

**Context.** The core and the units could live in one monorepo or in sibling repos.
**Decision.** Sibling repos under ProcessSimulator/: PlantSimCore, AmmoniaSim, UreaSim, ... Each unit has its own
venv with `pip install -e ../PlantSimCore` and declares `plantsim>=0.1,<0.2`.
**Consequences.** AmmoniaSim keeps its history and location. A core change and its unit updates are separate
commits, so `scripts/test_units.sh` runs every sibling unit's suite against the core working copy before any
core commit. Revisit (monorepo) if cross-repo changes become frequent.

**Superseded by 0007** (one repository).
