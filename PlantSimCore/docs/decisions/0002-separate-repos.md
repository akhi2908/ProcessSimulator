# 0002: Separate packages, editable installs (superseded by 0007)

**Context.** The core and the units could share one package or be separate packages.
**Decision.** Separate packages: `plantsim` (PlantSimCore/) and one package per unit, each unit with its own venv
and the core installed editable. Originally each lived in its own repository; ADR 0007 put them in one.
**Consequences.** `scripts/test_units.sh` runs every unit's suite against the core working copy before any core
commit.

**Superseded by 0007** (one repository; the separate packages and venvs remain).
