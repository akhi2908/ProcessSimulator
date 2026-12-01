# 0001: Shared core extracted at the second unit

**Context.** AmmoniaSim was written without a framework ("no framework until a second unit exists"). UreaSim is
the second unit and more will follow along the end-to-end chain.
**Decision.** Everything unit-agnostic moves out of AmmoniaSim into one package, `plantsim`, that every unit
depends on. Nothing is copied between units.
**Consequences.** One place to fix historian, instrument or viewer behaviour. Core changes can break units, hence
ADR 0002's guard. The extraction is checked by byte-identical AmmoniaSim outputs.
