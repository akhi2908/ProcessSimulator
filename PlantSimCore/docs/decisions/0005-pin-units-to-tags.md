# 0005: Units pin the core to a git tag

**Context.** With the plain editable sibling install (0002), a unit's `plantsim>=0.1,<0.2` names no location: a
fresh clone cannot install, an unrelated `plantsim` exists on PyPI (0.0.x), and no unit commit records which core
it was tested with.
**Decision.** Releases are git tags (`v0.1.0`, ...) whose version matches pyproject. Units depend on
`plantsim @ git+https://github.com/akhi2908/PlantSimCore.git@vX.Y.Z`. For core work, `pip install -e
../PlantSimCore` in the unit's venv still overrides the pin, and `scripts/test_units.sh` is unchanged.
**Consequences.** A unit installs from its own clone and each unit commit names its core. A core change reaches a
unit only through a new tag and a pin bump in that unit. Refines 0002; the repos stay separate.

**Superseded by 0007** (one repository).
