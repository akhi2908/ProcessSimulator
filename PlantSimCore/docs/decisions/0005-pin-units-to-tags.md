# 0005: Units pinned the core to a release tag (superseded by 0007)

**Context.** While the core was installed from a separate location, a unit's version range named no source and an
unrelated `plantsim` exists on PyPI (0.0.x).
**Decision.** Core releases are tags matching pyproject's version (now `plantsim-vX.Y.Z`). Units pinned one.
**Consequences.** Each unit commit named its core; a core change reached a unit only through a tag and a pin bump.

**Superseded by 0007**: units take the core from the same checkout and declare `plantsim>=0.3,<0.4`, a range the
PyPI package cannot satisfy.
