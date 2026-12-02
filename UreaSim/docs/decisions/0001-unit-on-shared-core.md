# 0001: A unit on the shared core

**Context.** UreaSim is the second unit of the simulated site. PlantSimCore was extracted from AmmoniaSim for it.
**Decision.** UreaSim is its own package (PlantSimCore ADR 0002) that implements `plantsim.unit.Unit` on the core
in `../PlantSimCore` (PlantSimCore ADR 0007). Nothing is copied from AmmoniaSim or the core.
**Consequences.** Control, instruments, historian, CLI and viewer behave exactly as in AmmoniaSim. CI runs
UreaSim's suites against every core commit (milestone 9).
