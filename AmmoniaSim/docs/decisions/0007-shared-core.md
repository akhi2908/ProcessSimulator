# 0007: Shared core package

**Context.** A second unit (urea) and more after it need the same control, instrument, historian, scenario, CLI
and viewer machinery. Copying it would let the units drift apart.
**Decision.** The unit-agnostic code moved to `plantsim` in `../PlantSimCore`, pinned to a release tag (PlantSimCore ADR 0005; editable only while changing the core). AmmoniaSim
keeps its physics, plant wiring, tags, fault types and HMI layouts, and exposes itself as `ammsim.unit.UNIT`.
**Consequences.** Core changes must keep this repo's suite green (`PlantSimCore/scripts/test_units.sh`). The
refactor was checked to leave every output byte-identical. Supersedes the plan's "no framework until a second
unit exists".
