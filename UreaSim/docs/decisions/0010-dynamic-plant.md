# 0010: Dynamic plant structure and simplifications

**Context.** Milestone 3 needs a dynamic plant with the PLAN's control loops, built from the milestone 1-2 models,
with no open source for equipment sizes, the condensing-temperature slope or the vacuum section.
**Decision.** Dynamic reactor stages, steam drum, level tanks and evaporator; the HP gas space settles in seconds,
so synthesis pressure is solved algebraically each scan. Synthesis pressure is controlled by the condenser steam
drum (PIC-201 moves the steam export valve: lower drum pressure, colder drum, more condensation). One vacuum
evaporator stage reaches the melt; melt water follows Raoult's law. Sizes and time constants are [ASM] in params.py.
**Consequences.** The 24 h test proves the loops hold setpoints, not that the dynamics are realistic; milestone 4
tests responses. The core's generate, replay and describe work for the unit.
