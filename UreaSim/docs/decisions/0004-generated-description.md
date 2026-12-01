# 0004: Description generated from code, physics text fixed

**Context.** As in AmmoniaSim, PROCESS_DESCRIPTION.md must never drift from the model.
**Decision.** A fixed `templates/process_physics.md` plus tables generated from params, tags and control loops by
`plantsim.describe.build`.
**Consequences.** The physics text changes only by editing the template; every tag and constant shown is the one
the simulator uses.
