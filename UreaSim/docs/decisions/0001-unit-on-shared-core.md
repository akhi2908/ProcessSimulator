# 0001: A separate repo, built on the shared core

**Context.** UreaSim is the second unit of the simulated site. PlantSimCore was extracted from AmmoniaSim for it.
**Decision.** UreaSim is a sibling repo (PlantSimCore ADR 0002) that implements `plantsim.unit.Unit` and pins the
core to a release tag (PlantSimCore ADR 0005). Nothing is copied from AmmoniaSim or the core.
**Consequences.** Control, instruments, historian, CLI and viewer behave exactly as in AmmoniaSim. A core change
reaches UreaSim only through a new tag and a pin bump; PlantSimCore CI runs UreaSim's suites (milestone 9).
