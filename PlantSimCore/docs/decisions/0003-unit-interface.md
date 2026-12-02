# 0003: The Unit interface

**Context.** The core must run any unit's plant without knowing its physics.
**Decision.** A frozen `Unit` dataclass (name, title, tags, faults, dt, make_plant, describe) and a duck-typed
plant with `step()`, `set(tag, value)` and `apply_faults([(type, magnitude)])`. No base classes or plug-in
registry.
**Consequences.** A unit is a few hundred lines of physics plus one `UNIT` definition. Fault-to-model mapping
stays in the unit, where the physics is.
